#!/usr/bin/env python3
"""paattu-studio: generate the takes of a job.json with ACE-Step 1.5 on any CUDA machine.

Used two ways:
  * on this PC by the `local` backend: paattu runs it with the separate ACE-Step venv
        <acestep-venv>/Scripts/python.exe colab_generate.py RUN/job.json --out RUN/takes --zip ""
  * on Google Colab by notebooks/acestep_colab.ipynb:
        /content/acevenv/bin/python /content/colab_generate.py /content/job.json

Writes OUT/take_XX.wav + OUT/meta.json (and optionally a zip). Out of memory never crashes the
job: each take walks a fallback ladder (fewer steps -> shorter duration -> offload more parts ->
smaller model) and is skipped, with the reason logged in meta.json, if nothing works.
Exit code 0 if at least one take was generated, 1 otherwise.

  * as a persistent worker (`python -m paattu server start`): `--serve DIR` keeps the model loaded
    and takes requests from a folder queue, so only the first job pays the model-load time.
    DIR/server.json (state + heartbeat), queue/<id>.json -> running/ -> done/<id>.json,
    logs/<id>.log, and the flag files DIR/stop and DIR/cancel/<id>.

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
import threading
import time
import zipfile
from datetime import datetime
from pathlib import Path

SCRIPT_VERSION = 5
XL_MODEL = "acestep-v15-xl-turbo"
TURBO_MODEL = "acestep-v15-turbo"
DEFAULT_MODEL = XL_MODEL
XL_MIN_VRAM_GB = 15.0         # below this the 4B XL DiT is not attempted
XL_NO_OFFLOAD_VRAM_GB = 20.0  # XL fits without CPU offload from here
LOW_VRAM_GB = 7.0             # ACE-Step tiers 1-2 (<= 6 GB): offload everything + int8
MIN_DURATION_S = 20.0         # shortest a take may be cut to by the OOM ladder
MAIN_REPO = "ACE-Step/Ace-Step1.5"  # vae + text encoder + 2B turbo (+ 1.7B LM, required by ACE-Step's check)
MODEL_REPOS = {XL_MODEL: "ACE-Step/acestep-v15-xl-turbo", TURBO_MODEL: MAIN_REPO}
REQUIRED_JOB_KEYS = ("run", "caption", "duration", "bpm", "takes")
REQUIRED_TAKE_KEYS = ("index", "seed", "lyrics")
# applied in this order when a take runs out of GPU memory
LADDER = ("fewer_steps", "shorter", "more_offload", "smaller_model")
MORE_OFFLOAD_ENV = {"ACESTEP_VAE_ON_CPU": "1", "ACESTEP_SAVE_MEMORY": "1", "ACESTEP_VAE_DECODE_CHUNK_SIZE": "128"}


class JobError(ValueError):
    pass


_LOG_SINK = None  # serve mode: the current request's log file (logs/<id>.log)


def log(msg: str) -> None:
    print(msg, flush=True)
    if _LOG_SINK is not None:
        try:
            _LOG_SINK.write(msg + "\n")
            _LOG_SINK.flush()
        except (OSError, ValueError):
            pass


# --------------------------------------------------------------------------- arguments / job
def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Generate paattu-studio takes with ACE-Step 1.5")
    ap.add_argument("job", type=Path, nargs="?", help="path to job.json")
    ap.add_argument("--out", type=Path, default=Path("/content/takes"), help="output folder for take_XX.wav")
    ap.add_argument("--zip", dest="zip_path", default="/content/takes.zip", help='zip to write ("" = no zip)')
    ap.add_argument("--project-root", type=Path, default=Path("/content/ACE-Step-1.5"), help="ACE-Step checkout")
    ap.add_argument("--cache", type=Path, default=None,
                    help="model cache dir (checkpoints + HF cache), e.g. /content/hf_cache or a Drive folder")
    ap.add_argument("--model", default="", help="override the model in job.json")
    ap.add_argument("--steps", type=int, default=0, help="override inference steps (default: job.json)")
    ap.add_argument("--only", default="", help="comma list of take indices to generate, e.g. 1,3")
    ap.add_argument("--dtype", default=os.environ.get("PAATTU_DTYPE", "auto"),
                    choices=["auto", "float32", "float16", "bfloat16"],
                    help="compute dtype; auto = bfloat16 on pre-Ampere GPUs (fp16 overflows to NaN there)")
    ap.add_argument("--vram-gb", type=float, default=0.0, help="pretend the GPU has this much VRAM (testing)")
    ap.add_argument("--dry-run", action="store_true", help="validate job and print the plan, no generation")
    ap.add_argument("--probe", action="store_true", help="print a JSON health report (torch, GPU, acestep) and exit")
    ap.add_argument("--serve", type=Path, default=None, help="run as a persistent worker on this queue folder")
    ap.add_argument("--idle-minutes", type=float, default=120.0,
                    help="serve: stop after this many idle minutes to free RAM/VRAM (0 = never)")
    a = ap.parse_args(argv)
    a.zip_path = Path(a.zip_path) if a.zip_path else None
    a.only_set = {int(x) for x in a.only.split(",") if x.strip()} if a.only else set()
    if not a.probe and a.serve is None and a.job is None:
        ap.error("job.json path is required")
    return a


def load_job(path: Path) -> dict:
    try:
        job = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise JobError(f"job file not found: {path}") from None
    except json.JSONDecodeError as e:
        raise JobError(f"{path} is not valid JSON: {e}") from None
    return validate_job(job, str(path))


def validate_job(job, path: str = "job") -> dict:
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


def take_params(job: dict, take: dict, steps: int | None = None, duration: float | None = None) -> dict:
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
        "duration": float(duration or job["duration"]),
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
    """initialize_service options (batch size is always 1; fp16 is chosen by ACE-Step on pre-Ampere GPUs).

    low VRAM (< 7 GB, e.g. GTX 1650 4 GB): ACE-Step's tier-1/2 recipe = CPU offload of the text
    encoder/VAE *and* the DiT between uses + int8 weight-only quantisation.
    low_memory = retry mode after an OOM on a bigger GPU.
    """
    xl = "xl" in model
    if vram_gb < LOW_VRAM_GB:
        return {"offload_to_cpu": True, "offload_dit_to_cpu": True, "quantization": "int8_weight_only",
                "compile_model": False}
    offload = low_memory or (xl and vram_gb < XL_NO_OFFLOAD_VRAM_GB)
    opts = {"offload_to_cpu": offload, "offload_dit_to_cpu": bool(low_memory and xl)}
    if xl and vram_gb < XL_NO_OFFLOAD_VRAM_GB:
        opts["quantization"] = "int8_weight_only"
    return opts


def is_oom(err) -> bool:
    text = f"{type(err).__name__}: {err}" if isinstance(err, BaseException) else str(err or "")
    t = text.lower()
    return "out of memory" in t or "outofmemory" in t or "cuda oom" in t or "cublas_status_alloc_failed" in t


def is_nan_error(err) -> bool:
    t = str(err or "").lower()
    return "nan or inf" in t or ("nan=" in t and "latents" in t)


def choose_dtype(requested: str, compute_major: int) -> str:
    """ACE-Step picks bf16 on Ampere+ and fp16 below, but fp16 diffusion overflows to NaN on
    pre-Ampere GPUs (seen on a GTX 1650). auto uses bfloat16 there instead: it has fp32's range,
    and it's emulated (slower) but needs the same RAM/VRAM as fp16. float32 needs about twice the
    CPU RAM with offload, so it is only the fallback if bf16 still gives NaN."""
    if requested and requested != "auto":
        return requested
    return "bfloat16" if 0 < compute_major < 8 else ""  # "" = ACE-Step default


def fmt_gb(n_bytes: float) -> str:
    return f"{n_bytes / 1e9:.1f} GB"


# --------------------------------------------------------------------------- outputs
def merge_results(out_dir: Path, results: list[dict]) -> list[dict]:
    """Keep the records of takes from an earlier meta.json that were not regenerated now
    (resume with --only makes just the missing takes) and whose wav still exists."""
    p = out_dir / "meta.json"
    try:
        old = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (OSError, json.JSONDecodeError):
        old = {}
    new_idx = {int(r["index"]) for r in results}
    kept = [r for r in old.get("takes", []) if int(r["index"]) not in new_idx and (out_dir / r["file"]).exists()]
    return sorted(kept + list(results), key=lambda r: int(r["index"]))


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
            clock=time.monotonic, cancelled=None) -> list[dict]:
    """Generate every take with `engine`. Never raises for a single take.

    engine.model: current model name
    engine.generate(params: dict, save_dir: Path) -> Path of a wav; raises on failure
    engine.recover(kind) -> bool: apply "more_offload" / "smaller_model"; False if not possible
    engine.last_vram_peak_gb (optional): peak VRAM of the last generate call

    OOM fallbacks (LADDER) persist for the following takes, so one OOM is not repeated per take.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = out_dir / "_raw"
    takes = [t for t in job["takes"] if not only or int(t["index"]) in only]
    full = float(job["duration"])
    state = {"steps": steps_override or int(job.get("inference_steps", 8)), "duration": full}
    used: set[str] = set()
    results: list[dict] = []
    n = len(takes)
    for k, take in enumerate(takes, 1):
        if cancelled is not None and cancelled():
            log(f"cancelled before take {k}/{n}")
            break
        idx = int(take["index"])
        rec = {"index": idx, "seed": int(take["seed"]), "script": take.get("script", ""),
               "file": f"take_{idx:02d}.wav", "status": "failed", "fallbacks": []}
        script = take.get("script", "") if take.get("script", "") not in ("", "none") else "instrumental"
        log(f"take {k}/{n} (take_{idx:02d}, seed {take['seed']}, {script}) "
            f"started: {engine.model}, {state['steps']} steps, {state['duration']:.0f} s")
        t0 = clock()
        attempts, err = 0, None
        while True:
            attempts += 1
            try:
                wav = engine.generate(take_params(job, take, state["steps"], state["duration"]), raw)
                shutil.copyfile(wav, out_dir / rec["file"])
                peak = getattr(engine, "last_vram_peak_gb", None)
                rec.update(status="ok", model=engine.model, steps=state["steps"], duration=state["duration"],
                           seconds=round(clock() - t0, 1), attempts=attempts,
                           vram_peak_gb=None if peak is None else round(peak, 2))
                break
            except Exception as e:  # noqa: BLE001 - one bad take must not stop the job
                err = e
                if is_nan_error(e) and "float32" not in used:
                    used.add("float32")
                    if engine.recover("float32"):
                        rec["fallbacks"].append("NaN output -> reload in float32")
                        log(f"  NaN output on take_{idx:02d}; fallback: reload in float32")
                        continue
                    break
                if not is_oom(e):
                    break
                step = next_fallback(state, used, engine, full)
                if step is None:
                    break
                rec["fallbacks"].append(step)
                log(f"  CUDA out of memory on take_{idx:02d}; fallback: {step}")
        if rec["status"] == "ok":
            peak = rec.get("vram_peak_gb")
            log(f"take {k}/{n} done in {rec['seconds']:.0f}s" + (f", VRAM peak {peak:.1f} GB" if peak else "")
                + f" -> {rec['file']}")
        else:
            rec["error"] = f"{type(err).__name__}: {err}"[:500] if err else "unknown error"
            log(f"take {k}/{n} FAILED after {attempts} attempt(s), skipped: {rec['error']}")
        results.append(rec)
        engine_cleanup = getattr(engine, "cleanup", None)
        if engine_cleanup:
            engine_cleanup()
    shutil.rmtree(raw, ignore_errors=True)
    return results


def next_fallback(state: dict, used: set[str], engine, full_duration: float) -> str | None:
    """Apply the next OOM fallback (each rung once, in LADDER order); returns its description,
    None when nothing is left (the take is then skipped)."""
    for kind in LADDER:
        if kind in used:
            continue
        used.add(kind)
        if kind == "fewer_steps" and state["steps"] > 4:
            old, state["steps"] = state["steps"], max(4, state["steps"] // 2)
            return f"inference steps {old} -> {state['steps']}"
        if kind == "shorter" and state["duration"] > MIN_DURATION_S:
            old = state["duration"]
            state["duration"] = float(max(MIN_DURATION_S, round(old * 0.75)))
            return f"duration {old:.0f} s -> {state['duration']:.0f} s (song {full_duration:.0f} s)"
        if kind in ("more_offload", "smaller_model") and engine.recover(kind):
            return ("offload more to CPU (VAE decode on CPU, save-memory mode)" if kind == "more_offload"
                    else f"smaller model {engine.model}")
    return None


class AceStepEngine:
    """Wraps ACE-Step 1.5 DiT-only generation with model fallback and OOM recovery."""

    def __init__(self, project_root: Path, models: list[str], vram_gb: float, dtype: str = ""):
        self.dtype = dtype  # "" = ACE-Step default
        self.project_root = Path(project_root)
        self.models = list(models)
        self.vram_gb = vram_gb
        self.model = ""
        self.low_memory = False
        self.dit = None
        self.llm = None
        self.last_vram_peak_gb = None
        self.max_vram_peak_gb = 0.0
        self._load_first_working()

    # -- loading
    def _handler(self):
        """AceStepHandler, with the compute dtype forced when self.dtype is set.

        initialize_service sets self.dtype (bf16/fp16) and then calls _validate_quantization_setup
        before any weights are loaded, so overriding the dtype there applies to every component."""
        from acestep.handler import AceStepHandler  # noqa: PLC0415

        if not self.dtype:
            return AceStepHandler()
        import torch  # noqa: PLC0415

        forced = getattr(torch, self.dtype)

        class DtypeHandler(AceStepHandler):
            def _validate_quantization_setup(self, **kw):
                super()._validate_quantization_setup(**kw)
                self.dtype = forced

        return DtypeHandler()

    def _load(self, model: str, low_memory: bool) -> None:
        from acestep.llm_inference import LLMHandler  # noqa: PLC0415

        self._free()
        opts = init_options(model, self.vram_gb, low_memory)
        log(f"loading {model} ({', '.join(f'{k}={v}' for k, v in opts.items())}, "
            f"dtype={self.dtype or 'acestep default'}) ...")
        t0 = time.monotonic()
        dit = self._handler()
        res = dit.initialize_service(project_root=str(self.project_root), config_path=model, device="cuda", **opts)
        status, ok = (res if isinstance(res, tuple) and len(res) == 2 else (str(res), True))
        if not ok or getattr(dit, "model", None) is None:
            raise RuntimeError(f"ACE-Step could not load {model}: {str(status)[:400]}")
        self.dit, self.llm = dit, LLMHandler()  # LLM left uninitialised: DiT-only
        self.model, self.low_memory = model, low_memory
        log(f"loaded {model} in {time.monotonic() - t0:.0f}s (dtype {getattr(dit, 'dtype', '?')})")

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
        self.cleanup()

    @staticmethod
    def cleanup() -> None:
        """Release cached GPU memory between takes."""
        gc.collect()
        try:
            import torch  # noqa: PLC0415

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except Exception:
            pass

    # -- generation
    def generate(self, params: dict, save_dir: Path) -> Path:
        import torch  # noqa: PLC0415
        from acestep.inference import GenerationConfig, GenerationParams, generate_music  # noqa: PLC0415

        save_dir.mkdir(parents=True, exist_ok=True)
        self.cleanup()
        torch.cuda.reset_peak_memory_stats()
        cfg = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[params["seed"]], audio_format="wav")
        try:
            res = generate_music(self.dit, self.llm, GenerationParams(**params), cfg, save_dir=str(save_dir))
        finally:
            self.last_vram_peak_gb = torch.cuda.max_memory_reserved() / 1e9
            self.max_vram_peak_gb = max(self.max_vram_peak_gb, self.last_vram_peak_gb)
        if not res.success or not res.audios or not res.audios[0].get("path"):
            raise RuntimeError(res.error or res.status_message or "ACE-Step returned no audio")
        return Path(res.audios[0]["path"])

    def recover(self, kind: str) -> bool:
        """OOM recovery: "more_offload" (reload with everything offloaded, VAE decode on CPU) or
        "smaller_model" (next model in the plan)."""
        try:
            if kind == "float32":
                if self.dtype == "float32":
                    return False
                self.dtype = "float32"
                self._load(self.model, low_memory=self.low_memory)
                return True
            if kind == "more_offload":
                os.environ.update(MORE_OFFLOAD_ENV)
                self._load(self.model, low_memory=True)
                return True
            if kind == "smaller_model":
                nxt = [m for m in self.models if m != self.model]
                if not nxt:
                    return False
                self.models = nxt
                self._load(nxt[0], low_memory=True)
                return True
        except Exception as e:  # noqa: BLE001
            log(f"recovery ({kind}) failed: {type(e).__name__}: {str(e)[:300]}")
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


def gpu_info() -> tuple[str, float, int]:
    """(name, VRAM GB, compute capability major)."""
    try:
        import torch  # noqa: PLC0415

        if not torch.cuda.is_available():
            return "", 0.0, 0
        p = torch.cuda.get_device_properties(0)
        return p.name, p.total_memory / 1e9, p.major
    except Exception:
        return "", 0.0, 0


def probe() -> dict:
    """Health report for `paattu doctor` (runs inside the ACE-Step venv)."""
    rep: dict = {"python": sys.version.split()[0], "executable": sys.executable}
    try:
        import torch  # noqa: PLC0415

        rep["torch"] = torch.__version__
        rep["torch_cuda_build"] = torch.version.cuda
        rep["cuda_ok"] = bool(torch.cuda.is_available())
        if rep["cuda_ok"]:
            p = torch.cuda.get_device_properties(0)
            rep["gpu"], rep["vram_gb"] = p.name, round(p.total_memory / 1e9, 2)
            rep["compute_capability"] = f"{p.major}.{p.minor}"
            free, _total = torch.cuda.mem_get_info()
            rep["vram_free_gb"] = round(free / 1e9, 2)
    except Exception as e:  # noqa: BLE001
        rep["torch_error"] = f"{type(e).__name__}: {e}"[:300]
    try:
        import acestep  # noqa: F401,PLC0415
        from acestep.inference import generate_music  # noqa: F401,PLC0415

        rep["acestep_ok"] = True
    except Exception as e:  # noqa: BLE001
        rep["acestep_ok"] = False
        rep["acestep_error"] = f"{type(e).__name__}: {e}"[:300]
    return rep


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
        log(f"total download about {fmt_gb(total)} into {ckpt_dir} (about {max(1, round(total / 20e6 / 60))} min "
            f"at 20 MB/s, faster on Colab); cached for re-runs")


# --------------------------------------------------------------------------- persistent worker
SERVER_HEARTBEAT_S = 5.0
SERVER_DIRS = ("queue", "running", "done", "logs", "cancel")


def _write_json_atomic(path: Path, data: dict, tries: int = 20) -> None:
    """Write via a temp file + rename. On Windows the rename fails while another process has the
    file open (the client reading server.json), so retry briefly."""
    tmp = path.with_suffix(path.suffix + f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    for i in range(tries):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if i == tries - 1:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


def clear_takes(out: Path, job: dict, only: set[int]) -> None:
    """Delete only the take files generated now; other takes (resume --only) are kept."""
    for t in job["takes"]:
        if not only or int(t["index"]) in only:
            (out / f"take_{int(t['index']):02d}.wav").unlink(missing_ok=True)


def serve_request(req: dict, rid: str, root: Path, state: dict, make_engine, gpu: str, vram: float,
                  dtype: str, set_status, clock=time.monotonic) -> dict:
    """Run one queued request with the loaded engine (loaded / reloaded only when the model differs)."""
    global _LOG_SINK
    with open(root / "logs" / f"{rid}.log", "w", encoding="utf-8") as lf:
        _LOG_SINK = lf
        try:
            job = validate_job(req.get("job"), f"request {rid}")
            out = Path(req["out_dir"])
            only = {int(i) for i in (req.get("only") or job.get("only") or [])}
            steps = int(req.get("steps") or 0)
            models = model_plan(req.get("model") or job.get("model", ""), vram)
            log(f"job {job['run']}: {len(job['takes'])} takes, {job['duration']} s, {job['bpm']} bpm, "
                f"steps {steps or job.get('inference_steps', 8)} (server)")
            load_seconds = 0.0
            if state.get("key") != (models[0], dtype) or state.get("engine") is None:
                set_status(state="loading", current=rid, model=models[0])
                state["engine"] = state["key"] = None
                gc.collect()
                t0 = clock()
                state["engine"] = make_engine(models, vram, dtype)
                state["key"] = (models[0], dtype)
                load_seconds = round(clock() - t0, 1)
            else:
                log(f"model {state['engine'].model} already loaded: no load time")
            engine = state["engine"]
            if hasattr(engine, "max_vram_peak_gb"):
                engine.max_vram_peak_gb = 0.0
            set_status(state="busy", current=rid, model=engine.model)
            out.mkdir(parents=True, exist_ok=True)
            clear_takes(out, job, only)
            t0 = clock()
            cancel_flag = root / "cancel" / rid
            results = run_job(job, out, engine, steps, only, clock=clock, cancelled=cancel_flag.exists)
            ok = [r for r in results if r["status"] == "ok"]
            peak = float(getattr(engine, "max_vram_peak_gb", 0.0) or 0.0)
            write_meta(out, job, merge_results(out, results), {
                "load_seconds": load_seconds, "gpu": gpu, "vram_gb": round(vram, 1), "script_version": SCRIPT_VERSION,
                "dtype": getattr(engine, "dtype", "") or "acestep default", "vram_peak_gb": round(peak, 2),
                "total_seconds": round(clock() - t0 + load_seconds, 1), "server": True})
            log(f"{len(ok)}/{len(results)} takes generated in {(clock() - t0) / 60:.1f} min, VRAM peak {peak:.1f} GB")
            status = "cancelled" if cancel_flag.exists() else "done"
            cancel_flag.unlink(missing_ok=True)
            return {"id": rid, "status": status, "ok": len(ok), "failed": len(results) - len(ok),
                    "load_seconds": load_seconds, "out_dir": str(out)}
        except Exception as e:  # noqa: BLE001 - a bad request must not kill the worker
            log(f"ERROR: {type(e).__name__}: {str(e)[:500]}")
            if state.get("engine") is None:
                state["key"] = None
            return {"id": rid, "status": "error", "error": f"{type(e).__name__}: {str(e)[:500]}"}
        finally:
            _LOG_SINK = None


def serve(root: Path, make_engine, gpu: str = "", vram: float = 0.0, dtype: str = "", idle_minutes: float = 120.0,
          poll: float = 1.0, clock=time.time, sleep=time.sleep, heartbeat: bool = True,
          max_requests: int | None = None) -> int:
    """Persistent worker loop. make_engine(models, vram, dtype) -> engine (see run_job)."""
    root = Path(root)
    for d in SERVER_DIRS:
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "stop").unlink(missing_ok=True)
    for stale in (root / "running").glob("*.json"):  # a crashed worker's request: run it again
        stale.replace(root / "queue" / stale.name)
    lock = threading.Lock()
    status = {"pid": os.getpid(), "state": "starting", "model": "", "dtype": dtype or "acestep default", "gpu": gpu,
              "vram_gb": round(vram, 1), "started": datetime.now().isoformat(timespec="seconds"),
              "started_ts": clock(), "heartbeat": clock(), "current": None, "served": 0,
              "idle_minutes": idle_minutes, "script_version": SCRIPT_VERSION}

    def set_status(**kw) -> None:
        with lock:
            status.update(kw)
            status["heartbeat"] = clock()
            try:
                _write_json_atomic(root / "server.json", status)
            except OSError as e:  # a status write must never break a job; the next beat retries
                log(f"warning: could not update server.json: {e}")

    stop_evt = threading.Event()
    if heartbeat:
        def beat() -> None:
            while not stop_evt.wait(SERVER_HEARTBEAT_S):
                set_status()
        threading.Thread(target=beat, daemon=True).start()
    state: dict = {"engine": None, "key": None}
    last_active = clock()
    set_status(state="idle")
    log(f"server ready in {root} (pid {os.getpid()}); idle stop after "
        f"{idle_minutes:g} min" if idle_minutes else f"server ready in {root} (pid {os.getpid()}); no idle stop")
    try:
        while True:
            if (root / "stop").exists():
                log("stop requested")
                break
            reqs = sorted((root / "queue").glob("*.json"), key=lambda q: (q.stat().st_mtime, q.name))
            if not reqs:
                if idle_minutes and clock() - last_active > idle_minutes * 60:
                    log(f"idle for {idle_minutes:g} min: stopping to free memory")
                    break
                sleep(poll)
                continue
            q = reqs[0]
            rid = q.stem
            running = root / "running" / q.name
            try:
                q.replace(running)
                req = json.loads(running.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as e:
                _write_json_atomic(root / "done" / q.name, {"id": rid, "status": "error", "error": f"bad request: {e}"})
                running.unlink(missing_ok=True)
                continue
            log(f"request {rid}: {req.get('job', {}).get('run', '?')}")
            result = serve_request(req, rid, root, state, make_engine, gpu, vram, dtype, set_status)
            result["finished"] = datetime.now().isoformat(timespec="seconds")
            _write_json_atomic(root / "done" / q.name, result)
            running.unlink(missing_ok=True)
            last_active = clock()
            set_status(state="idle", current=None, served=status["served"] + 1,
                       model=getattr(state.get("engine"), "model", "") or "")
            if max_requests and status["served"] >= max_requests:
                break
    finally:
        stop_evt.set()
        set_status(state="stopped", current=None)
        (root / "stop").unlink(missing_ok=True)
        state["engine"] = None
    return 0


def main_serve(a) -> int:
    gpu, vram, major = gpu_info()
    vram = a.vram_gb or vram
    if not gpu:
        log("ERROR: no CUDA GPU visible to torch; the server needs the GPU")
        return 2
    dtype = choose_dtype(a.dtype, major)
    setup_cache(a.cache)

    def make_engine(models, vram_gb, dt):
        return AceStepEngine(a.project_root, models, vram_gb, dt)

    log(f"GPU: {gpu} {vram:.1f} GB (compute {major}.x), dtype {dtype or 'acestep default'}")
    return serve(a.serve, make_engine, gpu, vram, dtype, a.idle_minutes)


def main(argv: list[str] | None = None) -> int:
    a = parse_args(argv)
    if a.probe:
        print(json.dumps(probe()), flush=True)
        return 0
    if a.serve is not None:
        return main_serve(a)
    try:
        job = load_job(a.job)
    except JobError as e:
        log(f"ERROR: {e}")
        return 2
    # dry run never touches torch / the GPU: plan as if on a free Colab T4 (or --vram-gb)
    if a.dry_run:
        gpu, vram, major = "(dry run)", a.vram_gb or 15.8, 7
    else:
        gpu, vram, major = gpu_info()
        vram = a.vram_gb or vram
    dtype = choose_dtype(a.dtype, major)
    models = model_plan(a.model or job.get("model", ""), vram)
    log(f"job {job['run']}: {len(job['takes'])} takes, {job['duration']} s, {job['bpm']} bpm, "
        f"steps {a.steps or job.get('inference_steps', 8)}")
    log(f"GPU: {gpu or 'none'} {vram:.1f} GB (compute {major}.x) -> model plan: {' then '.join(models)}; "
        f"options {init_options(models[0], vram)}, dtype {dtype or 'acestep default'}")
    if a.dry_run:
        for t in job["takes"]:
            log(f"  take_{int(t['index']):02d} seed {t['seed']} {t.get('script', '')}: "
                f"{len(t['lyrics'].splitlines())} lyric lines")
        return 0
    if not gpu:
        log("ERROR: no CUDA GPU visible to torch. In Colab: Runtime > Change runtime type > T4 GPU. "
            "On a PC: check the NVIDIA driver and that the ACE-Step venv has a CUDA torch build.")
        return 2
    ckpt = setup_cache(a.cache) or (a.project_root / "checkpoints")
    print_download_plan(Path(ckpt), models)

    a.out.mkdir(parents=True, exist_ok=True)
    only = a.only_set or {int(i) for i in job.get("only") or []}  # resume: only the missing takes
    clear_takes(a.out, job, only)  # overwrite only the takes generated now; others are kept
    t0 = time.monotonic()
    try:
        engine = AceStepEngine(a.project_root, models, vram, dtype)
    except Exception as e:  # noqa: BLE001
        log(f"ERROR: {e}")
        write_meta(a.out, job, [], {"error": str(e)[:500], "gpu": gpu})
        return 1
    load_seconds = round(time.monotonic() - t0, 1)
    results = run_job(job, a.out, engine, a.steps, only)
    ok = [r for r in results if r["status"] == "ok"]
    write_meta(a.out, job, merge_results(a.out, results), {"load_seconds": load_seconds, "gpu": gpu, "vram_gb": round(vram, 1), "script_version": SCRIPT_VERSION,
                                     "dtype": engine.dtype or "acestep default",
                                     "vram_peak_gb": round(engine.max_vram_peak_gb, 2),
                                     "total_seconds": round(time.monotonic() - t0, 1)})
    if a.zip_path:
        zip_takes(a.out, a.zip_path, a.job)
    log(f"{len(ok)}/{len(results)} takes generated in {(time.monotonic() - t0) / 60:.1f} min, "
        f"VRAM peak {engine.max_vram_peak_gb:.1f} GB" + (f" -> {a.zip_path}" if a.zip_path else ""))
    for r in results:
        if r["status"] != "ok":
            log(f"  skipped take_{r['index']:02d}: {r.get('error', '')}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
