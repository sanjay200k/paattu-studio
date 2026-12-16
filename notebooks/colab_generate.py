#!/usr/bin/env python3
"""paattu-studio: generate the takes of a job.json with ACE-Step 1.5 (Colab / any CUDA machine).

Usage (Colab, inside the Python 3.11 venv made by the notebook):
    /content/acevenv/bin/python /content/colab_generate.py /content/job.json

Writes OUT/take_XX.wav + OUT/meta.json and zips them to ZIP (default /content/takes.zip).
A take that fails (e.g. CUDA out of memory twice) is logged in meta.json and skipped: the job
never crashes as a whole. Exit code 0 if at least one take was generated, 1 otherwise.

This file is stdlib-only at import time (torch/acestep are imported lazily) so it can be tested
without a GPU. Keep it in sync with the embedded copy in notebooks/acestep_colab.ipynb by running
`python scripts/build_colab_notebook.py` (a test checks this).
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import shutil
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

SCRIPT_VERSION = 2
XL_MODEL = "acestep-v15-xl-turbo"
TURBO_MODEL = "acestep-v15-turbo"
DEFAULT_MODEL = XL_MODEL
XL_MIN_VRAM_GB = 15.0       # below this the 4B XL DiT is not attempted
XL_NO_OFFLOAD_VRAM_GB = 20.0  # XL fits without CPU offload from here
MAIN_REPO = "ACE-Step/Ace-Step1.5"  # vae + text encoder + 2B turbo (+ 1.7B LM, required by ACE-Step's check)
MODEL_REPOS = {XL_MODEL: "ACE-Step/acestep-v15-xl-turbo", TURBO_MODEL: MAIN_REPO}
REQUIRED_JOB_KEYS = ("run", "caption", "duration", "bpm", "takes")
REQUIRED_TAKE_KEYS = ("index", "seed", "lyrics")


class JobError(ValueError):
    pass


def log(msg: str) -> None:
    print(msg, flush=True)


# --------------------------------------------------------------------------- arguments / job
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Generate paattu-studio takes with ACE-Step 1.5")
    ap.add_argument("job", type=Path, help="path to job.json (from python -m paattu resume RUN --backend colab)")
    ap.add_argument("--out", type=Path, default=Path("/content/takes"), help="output folder for take_XX.wav")
    ap.add_argument("--zip", dest="zip_path", type=Path, default=Path("/content/takes.zip"), help="zip to write")
    ap.add_argument("--project-root", type=Path, default=Path("/content/ACE-Step-1.5"), help="ACE-Step checkout")
    ap.add_argument("--cache", type=Path, default=None,
                    help="model cache dir (checkpoints + HF cache), e.g. /content/hf_cache or a Drive folder")
    ap.add_argument("--model", default="", help="override the model in job.json")
    ap.add_argument("--steps", type=int, default=0, help="override inference steps (default: job.json)")
    ap.add_argument("--only", default="", help="comma list of take indices to generate, e.g. 1,3")
    ap.add_argument("--dry-run", action="store_true", help="validate job and print the plan, no generation")
    a = ap.parse_args(argv)
    a.only_set = {int(x) for x in a.only.split(",") if x.strip()} if a.only else set()
    return a


def load_job(path: Path) -> dict:
    try:
        job = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise JobError(f"job file not found: {path}") from None
    except json.JSONDecodeError as e:
        raise JobError(f"{path} is not valid JSON: {e}") from None
    if not isinstance(job, dict):
        raise JobError(f"{path}: expected a JSON object")
    missing = [k for k in REQUIRED_JOB_KEYS if k not in job]
    if missing:
        raise JobError(f"{path}: missing keys {missing} (is this a paattu job.json?)")
    if not isinstance(job["takes"], list) or not job["takes"]:
        raise JobError(f"{path}: 'takes' must be a non-empty list")
    for t in job["takes"]:
        miss = [k for k in REQUIRED_TAKE_KEYS if k not in t]
        if miss:
            raise JobError(f"{path}: take {t.get('index', '?')} is missing {miss}")
    return job


def take_params(job: dict, take: dict, steps: int | None = None) -> dict:
    """Keyword arguments for acestep.inference.GenerationParams for one take."""
    return {
        "task_type": "text2music",
        "caption": job["caption"],
        "lyrics": take["lyrics"],
        "instrumental": bool(job.get("instrumental", False)),
        "vocal_language": job.get("vocal_language", "unknown"),
        "bpm": job.get("bpm"),
        "keyscale": job.get("keyscale", ""),
        "timesignature": str(job.get("timesignature", "")),
        "duration": float(job["duration"]),
        "inference_steps": int(steps or job.get("inference_steps", 8)),
        "guidance_scale": float(job.get("guidance_scale", 7.0)),
        "shift": float(job.get("shift", 3.0)),
        "seed": int(take["seed"]),
        "thinking": False,  # DiT-only: lyrics and caption come from paattu, no LM planning
        "use_cot_metas": False,
        "use_cot_caption": False,
        "use_cot_language": False,
    }


# --------------------------------------------------------------------------- model choice
def model_plan(job_model: str, vram_gb: float) -> list[str]:
    """Models to try in order. XL only with >= 15 GB VRAM; 2B turbo is always the fallback."""
    wanted = job_model or DEFAULT_MODEL
    if wanted == XL_MODEL and vram_gb < XL_MIN_VRAM_GB:
        return [TURBO_MODEL]
    return [wanted] if wanted == TURBO_MODEL else [wanted, TURBO_MODEL]


def init_options(model: str, vram_gb: float, low_memory: bool = False) -> dict:
    """initialize_service options. low_memory = retry mode after an OOM."""
    xl = "xl" in model
    offload = low_memory or (xl and vram_gb < XL_NO_OFFLOAD_VRAM_GB)
    opts = {"offload_to_cpu": offload, "offload_dit_to_cpu": bool(low_memory and xl)}
    if xl and vram_gb < XL_NO_OFFLOAD_VRAM_GB:
        opts["quantization"] = "int8_weight_only"
    return opts


def is_oom(err) -> bool:
    text = f"{type(err).__name__}: {err}" if isinstance(err, BaseException) else str(err or "")
    t = text.lower()
    return "out of memory" in t or "outofmemory" in t or "cuda oom" in t or "cublas_status_alloc_failed" in t


def fmt_gb(n_bytes: float) -> str:
    return f"{n_bytes / 1e9:.1f} GB"


# --------------------------------------------------------------------------- outputs
def write_meta(out_dir: Path, job: dict, results: list[dict], extra: dict | None = None) -> Path:
    meta = {
        "version": SCRIPT_VERSION,
        "job_run": job["run"],
        "job_created": job.get("created", ""),
        "base_seed": job.get("base_seed"),
        "model_requested": job.get("model", ""),
        "generated": datetime.now().isoformat(timespec="seconds"),
        "takes": [r for r in results if r.get("status") == "ok"],
        "failed": [r for r in results if r.get("status") != "ok"],
    }
    meta.update(extra or {})
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / "meta.json"
    p.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def zip_takes(out_dir: Path, zip_path: Path, job_path: Path | None = None) -> Path:
    """takes.zip = takes/take_XX.wav + takes/meta.json (+ takes/job.json for reference)."""
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = zip_path.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out_dir.glob("take_*.wav")):
            z.write(f, f"takes/{f.name}")
        if (out_dir / "meta.json").exists():
            z.write(out_dir / "meta.json", "takes/meta.json")
        if job_path and Path(job_path).exists():
            z.write(job_path, "takes/job.json")
    tmp.replace(zip_path)
    return zip_path


# --------------------------------------------------------------------------- generation loop
def run_job(job: dict, out_dir: Path, engine, steps_override: int = 0, only: set[int] | None = None,
            clock=time.monotonic) -> list[dict]:
    """Generate every take with `engine` (see AceStepEngine). Never raises for a single take.

    engine.generate(params: dict, save_dir: Path) -> Path of a wav; raises on failure.
    engine.recover(level) -> bool: switch to a lower-memory setup; False when nothing is left to try.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = out_dir / "_raw"
    takes = [t for t in job["takes"] if not only or int(t["index"]) in only]
    results: list[dict] = []
    n = len(takes)
    for k, take in enumerate(takes, 1):
        idx = int(take["index"])
        steps = steps_override or int(job.get("inference_steps", 8))
        rec = {"index": idx, "seed": int(take["seed"]), "script": take.get("script", ""),
               "file": f"take_{idx:02d}.wav", "status": "failed"}
        log(f"take {k}/{n} (take_{idx:02d}, seed {take['seed']}, {take.get('script', '')}) started "
            f"with {engine.model} ...")
        t0 = clock()
        attempts, err = 0, None
        while attempts < 3:
            attempts += 1
            try:
                wav = engine.generate(take_params(job, take, steps), raw)
                shutil.copyfile(wav, out_dir / rec["file"])
                rec.update(status="ok", model=engine.model, steps=steps, seconds=round(clock() - t0, 1),
                           attempts=attempts)
                break
            except Exception as e:  # noqa: BLE001 - one bad take must not stop the job
                err = e
                if not is_oom(e) or attempts >= 3:
                    break
                log(f"  CUDA out of memory on take_{idx:02d} (attempt {attempts}); freeing memory and retrying "
                    f"with a lower-memory setup")
                if attempts == 1:
                    steps = max(4, steps // 2)
                if not engine.recover(attempts):
                    break
        if rec["status"] == "ok":
            log(f"take {k}/{n} done in {rec['seconds']:.0f}s -> {rec['file']}")
        else:
            rec["error"] = f"{type(err).__name__}: {err}"[:500] if err else "unknown error"
            log(f"take {k}/{n} FAILED after {attempts} attempt(s), skipped: {rec['error']}")
        results.append(rec)
    shutil.rmtree(raw, ignore_errors=True)
    return results


class AceStepEngine:
    """Wraps ACE-Step 1.5 DiT-only generation with model fallback and OOM recovery."""

    def __init__(self, project_root: Path, models: list[str], vram_gb: float):
        self.project_root = Path(project_root)
        self.models = list(models)
        self.vram_gb = vram_gb
        self.model = ""
        self.low_memory = False
        self.dit = None
        self.llm = None
        self.ok_with_current = False
        self._load_first_working()

    # -- loading
    def _load(self, model: str, low_memory: bool) -> None:
        from acestep.handler import AceStepHandler  # noqa: PLC0415
        from acestep.llm_inference import LLMHandler  # noqa: PLC0415

        self._free()
        opts = init_options(model, self.vram_gb, low_memory)
        log(f"loading {model} ({', '.join(f'{k}={v}' for k, v in opts.items())}) ...")
        t0 = time.monotonic()
        dit = AceStepHandler()
        res = dit.initialize_service(project_root=str(self.project_root), config_path=model, device="cuda", **opts)
        status, ok = (res if isinstance(res, tuple) and len(res) == 2 else (str(res), True))
        if not ok or getattr(dit, "model", None) is None:
            raise RuntimeError(f"ACE-Step could not load {model}: {str(status)[:400]}")
        self.dit, self.llm = dit, LLMHandler()  # LLM left uninitialised: DiT-only
        self.model, self.low_memory, self.ok_with_current = model, low_memory, False
        log(f"loaded {model} in {time.monotonic() - t0:.0f}s")

    def _load_first_working(self) -> None:
        last = None
        while self.models:
            model = self.models[0]
            try:
                self._load(model, low_memory=False)
                return
            except Exception as e:  # noqa: BLE001
                last = e
                log(f"could not load {model}: {type(e).__name__}: {str(e)[:300]}")
                self.models.pop(0)
                if self.models:
                    log(f"falling back to {self.models[0]}")
        raise RuntimeError(f"no ACE-Step model could be loaded: {last}")

    def _free(self) -> None:
        self.dit = self.llm = None
        gc.collect()
        try:
            import torch  # noqa: PLC0415

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    # -- generation
    def generate(self, params: dict, save_dir: Path) -> Path:
        from acestep.inference import GenerationConfig, GenerationParams, generate_music  # noqa: PLC0415

        save_dir.mkdir(parents=True, exist_ok=True)
        cfg = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[params["seed"]], audio_format="wav")
        res = generate_music(self.dit, self.llm, GenerationParams(**params), cfg, save_dir=str(save_dir))
        if not res.success or not res.audios or not res.audios[0].get("path"):
            raise RuntimeError(res.error or res.status_message or "ACE-Step returned no audio")
        self.ok_with_current = True
        return Path(res.audios[0]["path"])

    def recover(self, level: int) -> bool:
        """After an OOM: 1st -> reload same model with CPU offload; 2nd -> next (smaller) model."""
        try:
            if level == 1 and not self.low_memory:
                self._load(self.model, low_memory=True)
                return True
            nxt = [m for m in self.models if m != self.model]
            if nxt:
                self.models = nxt
                log(f"switching to {nxt[0]} for the remaining takes")
                self._load(nxt[0], low_memory=True)
                return True
        except Exception as e:  # noqa: BLE001
            log(f"recovery failed: {type(e).__name__}: {str(e)[:300]}")
        self._free()
        return False


# --------------------------------------------------------------------------- environment
def setup_cache(cache: Path | None) -> Path | None:
    if not cache:
        return None
    cache = Path(cache)
    (cache / "checkpoints").mkdir(parents=True, exist_ok=True)
    (cache / "hf").mkdir(parents=True, exist_ok=True)
    os.environ["ACESTEP_CHECKPOINTS_DIR"] = str(cache / "checkpoints")
    os.environ.setdefault("HF_HOME", str(cache / "hf"))
    return cache / "checkpoints"


def gpu_info() -> tuple[str, float]:
    try:
        import torch  # noqa: PLC0415

        if not torch.cuda.is_available():
            return "", 0.0
        p = torch.cuda.get_device_properties(0)
        return p.name, p.total_memory / 1e9
    except Exception:
        return "", 0.0


def print_download_plan(ckpt_dir: Path, models: list[str]) -> None:
    """Say what will be downloaded (and how big) before ACE-Step starts downloading."""
    need = []
    main_parts = ("acestep-v15-turbo", "vae", "Qwen3-Embedding-0.6B", "acestep-5Hz-lm-1.7B")
    if not all((ckpt_dir / p).is_dir() and any((ckpt_dir / p).iterdir()) for p in main_parts):
        need.append(MAIN_REPO)
    for m in models[:1]:
        repo = MODEL_REPOS.get(m)
        if repo and repo != MAIN_REPO and not ((ckpt_dir / m).is_dir() and any((ckpt_dir / m).iterdir())):
            need.append(repo)
    if not need:
        log(f"model weights already cached in {ckpt_dir} (no download)")
        return
    total = 0
    for repo in need:
        try:
            from huggingface_hub import HfApi  # noqa: PLC0415

            info = HfApi().model_info(repo, files_metadata=True)
            size = sum((s.size or 0) for s in info.siblings or [])
            total += size
            log(f"will download {repo}: {fmt_gb(size)}")
        except Exception as e:  # noqa: BLE001
            log(f"will download {repo} (size unknown: {type(e).__name__})")
    if total:
        log(f"total download about {fmt_gb(total)} into {ckpt_dir} "
            f"(roughly {max(1, round(total / 1e9 / 0.15 / 60))} min at 150 MB/s); cached for re-runs")


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    try:
        job = load_job(a.job)
    except JobError as e:
        log(f"ERROR: {e}")
        return 2
    # dry run never touches torch / the local GPU: plan as if on a free Colab T4
    gpu, vram = ("Tesla T4 (assumed, dry run)", 15.8) if a.dry_run else gpu_info()
    models = model_plan(a.model or job.get("model", ""), vram)
    log(f"job {job['run']}: {len(job['takes'])} takes, {job['duration']} s, {job['bpm']} bpm, "
        f"steps {a.steps or job.get('inference_steps', 8)}")
    log(f"GPU: {gpu or 'none'} {vram:.1f} GB -> model plan: {' then '.join(models)}")
    if a.dry_run:
        for t in job["takes"]:
            log(f"  take_{int(t['index']):02d} seed {t['seed']} {t.get('script', '')}: "
                f"{len(t['lyrics'].splitlines())} lyric lines")
        return 0
    if not gpu:
        log("ERROR: no CUDA GPU. In Colab: Runtime > Change runtime type > T4 GPU, then run all again.")
        return 2
    ckpt = setup_cache(a.cache) or (a.project_root / "checkpoints")
    print_download_plan(Path(ckpt), models)

    if a.out.exists():
        for f in a.out.glob("take_*.wav"):
            f.unlink()
    t0 = time.monotonic()
    try:
        engine = AceStepEngine(a.project_root, models, vram)
    except Exception as e:  # noqa: BLE001
        log(f"ERROR: {e}")
        write_meta(a.out, job, [], {"error": str(e)[:500], "gpu": gpu})
        return 1
    results = run_job(job, a.out, engine, a.steps, a.only_set)
    write_meta(a.out, job, results, {"gpu": gpu, "vram_gb": round(vram, 1), "script_version": SCRIPT_VERSION})
    ok = [r for r in results if r["status"] == "ok"]
    zip_takes(a.out, a.zip_path, a.job)
    log(f"{len(ok)}/{len(results)} takes generated in {(time.monotonic() - t0) / 60:.1f} min -> {a.zip_path}")
    for r in results:
        if r["status"] != "ok":
            log(f"  skipped take_{r['index']:02d}: {r.get('error', '')}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
