"""Music generation with ACE-Step 1.5 (MIT) through pluggable backends.

auto = MUSIC_BACKEND from .env (default: local)
  local     this PC's GPU: notebooks/colab_generate.py run by the separate ACE-Step venv
            (ACESTEP_VENV, ACESTEP_ROOT, PAATTU_MODEL_CACHE); 4 GB-VRAM settings + OOM fallbacks
  hf_space  optional: gradio_client against the ACE-Step Space (ACESTEP_SPACE)
  colab     optional: writes job.json for notebooks/acestep_colab.ipynb; import with --import
"""
from __future__ import annotations

import importlib.util
import json
import os
import random
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

import yaml

from . import config
from .brief import Brief
from .lyrics import model_lyrics

DEFAULT_SPACE = "ACE-Step/Ace-Step-v1.5"
SPACE_MAP = config.DATA_DIR / "acestep_space_map.yaml"
DEFAULT_MODEL = {"hf_space": "acestep-v15-xl-turbo", "local": "acestep-v15-turbo",  # 2B turbo fits 4 GB
                 "colab": "acestep-v15-xl-turbo"}  # colab_generate.py falls back to turbo on small GPUs / OOM
MODEL_TAGS = {"inst": "[Instrumental]", "pre-chorus": "[Pre-Chorus]"}


class GenerationError(RuntimeError):
    pass


# --------------------------------------------------------------------------- job
CLARITY_TAGS = "clear diction, slow vocal delivery, vocals upfront"
CLARITY_BPM_FACTOR = 0.9


def clarity_bpm(bpm: int) -> int:
    """--clarity: 10 % slower so the words have room."""
    return max(40, round(bpm * CLARITY_BPM_FACTOR))


def caption_for(brief: Brief, clarity: bool = False) -> str:
    p = brief.preset_obj
    parts = [p.style_tags, brief.mood]
    if brief.vocal != "none":
        parts.append(f"clear {brief.vocal} tamil vocals, tamil lyrics")
        if clarity:
            parts.append(CLARITY_TAGS)
    else:
        parts.append("instrumental, no vocals")
    seen: list[str] = []
    for tag in ", ".join(x for x in parts if x).split(","):
        t = tag.strip()
        if t and t.lower() not in (s.lower() for s in seen):
            seen.append(t)
    return ", ".join(seen)[:512]


def to_model_tags(text: str) -> str:
    """[verse] -> [Verse], [inst] -> [Instrumental]; blank line between sections."""
    out: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            tag = s[1:-1].strip().lower()
            if out and out[-1] != "":
                out.append("")
            out.append(MODEL_TAGS.get(tag, f"[{tag.title()}]"))
        elif s:
            out.append(s)
    return "\n".join(out).strip()


def ensure_structure_intro(text: str, structure: list[str]) -> str:
    """Preset starts with [intro] but the lyrics don't: prepend an instrumental [intro] tag so the
    model still gets the preset structure."""
    if not structure or structure[0] != "intro" or not text.strip():
        return text
    tags = [l.strip()[1:-1].strip().lower() for l in text.splitlines()
            if l.strip().startswith("[") and l.strip().endswith("]")]
    if "intro" in tags:
        return text
    return "[intro]\n\n" + text.lstrip()


def build_job(run, brief: Brief, n_takes: int = 4, base_seed: int | None = None, backend: str = "auto",
              tamil: str = "", tanglish: str = "", steps: int = 8, shift: float = 3.0,
              model: str = "acestep-v15-turbo", bpm: int | None = None,
              clarity: bool = False) -> dict[str, Any]:
    """bpm: overrides the brief's tempo (--bpm). clarity: 10 % slower + diction tags (--clarity)."""
    base_bpm = bpm or brief.effective_bpm
    bpm_source = "flag" if bpm else ("brief" if brief.bpm else "preset")
    final_bpm = clarity_bpm(base_bpm) if clarity and not brief.instrumental else base_bpm
    base_seed = base_seed if base_seed is not None else random.randint(1, 2**31 - 1000)
    takes = []
    for i in range(n_takes):
        if brief.instrumental:
            lyr, script = "[Instrumental]", "none"
        else:
            raw, script = model_lyrics(brief, tamil, tanglish, i)
            lyr = to_model_tags(ensure_structure_intro(raw, brief.structure))
        takes.append({"index": i + 1, "seed": base_seed + i, "lyrics": lyr, "script": script})
    return {
        "version": 1,
        "created": datetime.now().isoformat(timespec="seconds"),
        "run": run.name,
        "backend": backend,
        "model": model,
        "caption": caption_for(brief, clarity=clarity),
        "instrumental": brief.instrumental,
        "vocal_language": "unknown" if brief.instrumental else "ta",
        "duration": brief.target_seconds,
        "bpm": final_bpm,
        "bpm_source": bpm_source,
        "clarity": bool(clarity and not brief.instrumental),
        "keyscale": "",
        "timesignature": "4",
        "inference_steps": steps,
        "guidance_scale": 7.0,
        "shift": shift,
        "thinking": False,
        "base_seed": base_seed,
        "takes": takes,
        "brief": brief.model_dump(),
    }


# --------------------------------------------------------------------------- helpers
def to_wav(src: Path, dst: Path) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ar", "48000", "-ac", "2",
                    "-c:a", "pcm_s16le", str(dst)], check=True)
    return dst


def take_path(out_dir: Path, index: int) -> Path:
    return out_dir / f"take_{index:02d}.wav"


class Backend(Protocol):
    name: str

    def available(self) -> tuple[bool, str]: ...
    def generate(self, job: dict, out_dir: Path) -> list[Path]: ...


# --------------------------------------------------------------------------- hf_space
@dataclass
class HFSpaceBackend:
    space: str = ""
    name: str = "hf_space"

    def __post_init__(self) -> None:
        self.space = self.space or config.env("ACESTEP_SPACE", DEFAULT_SPACE)

    def available(self) -> tuple[bool, str]:
        if importlib.util.find_spec("gradio_client") is None:
            return False, "gradio_client not installed"
        return True, f"Space {self.space}" + (" (HF_TOKEN set)" if config.env("HF_TOKEN") else " (anonymous: lower ZeroGPU quota)")

    def client(self):
        from gradio_client import Client  # noqa: PLC0415

        token = config.env("HF_TOKEN") or None
        try:
            return Client(self.space, token=token, verbose=False)
        except TypeError:  # older gradio_client uses hf_token
            return Client(self.space, hf_token=token, verbose=False)

    @staticmethod
    def build_kwargs(job: dict, take: dict, mapping: dict) -> dict:
        kw = dict(mapping.get("fixed", {}))
        if "selected_model" in kw and job.get("model"):
            kw["selected_model"] = job["model"]
        values = {
            "caption": job["caption"], "lyrics": take["lyrics"], "bpm": job["bpm"],
            "keyscale": job["keyscale"], "timesignature": job["timesignature"],
            "vocal_language": job["vocal_language"], "inference_steps": job["inference_steps"],
            "guidance_scale": job["guidance_scale"], "seed": str(take["seed"]),
            "duration": job["duration"], "shift": job["shift"], "thinking": job["thinking"],
        }
        for field, arg in mapping.get("args", {}).items():
            if field in values:
                kw[arg] = values[field]
        return kw

    def generate(self, job: dict, out_dir: Path) -> list[Path]:
        """One Space call per take. A failed take does not stop the batch: finished takes are kept,
        failures are recorded in takes/meta.json, and resume makes only the missing takes."""
        import time  # noqa: PLC0415

        mapping = yaml.safe_load(SPACE_MAP.read_text(encoding="utf-8"))
        ret = mapping.get("returns", {})
        only = {int(i) for i in job.get("only") or []}
        todo = [t for t in job["takes"] if not only or int(t["index"]) in only]
        out: list[Path] = []
        results: list[dict] = []
        try:
            client = self.client()
        except Exception as e:
            raise GenerationError(f"could not connect to Space {self.space}: {e}") from e
        for take in todo:
            rec = {"index": take["index"], "seed": take["seed"], "script": take.get("script", ""),
                   "file": take_path(out_dir, take["index"]).name, "status": "failed", "fallbacks": []}
            t0 = time.monotonic()
            try:
                kw = self.build_kwargs(job, take, mapping)
                result = client.predict(api_name=mapping["api_name"], **kw)
                audio = result[ret.get("audio", 0)] if isinstance(result, (list, tuple)) else result
                if isinstance(audio, dict):
                    audio = audio.get("path") or audio.get("value")
                if not audio:
                    raise GenerationError(f"Space returned no audio: {str(result)[:300]}")
                if isinstance(result, (list, tuple)) and "seed" in ret:
                    take["returned_seed"] = str(result[ret["seed"]])
                out.append(to_wav(Path(audio), take_path(out_dir, take["index"])))
                rec.update(status="ok", model=job.get("model", ""), steps=job.get("inference_steps"),
                           duration=job.get("duration"), seconds=round(time.monotonic() - t0, 1))
            except Exception as e:  # one failed take must not lose the others
                rec["error"] = f"{type(e).__name__}: {e}"[:500]
            results.append(rec)
        write_backend_meta(out_dir, job, results, {"gpu": f"HF Space {self.space}"})
        failed = [r for r in results if r["status"] != "ok"]
        job["generation"] = {"failed": [f"take_{int(r['index']):02d}: {r['error']}" for r in failed]}
        if not out:
            raise GenerationError("Space produced no takes:\n  " + "\n  ".join(job["generation"]["failed"]))
        return out


def write_backend_meta(out_dir: Path, job: dict, results: list[dict], extra: dict | None = None) -> Path:
    """takes/meta.json in the same format as the generator script (merged with earlier takes)."""
    from importlib import util as _u  # noqa: PLC0415

    spec = _u.spec_from_file_location("_paattu_colab_generate", config.GENERATOR_SCRIPT)
    mod = _u.module_from_spec(spec)
    spec.loader.exec_module(mod)  # stdlib-only at import time
    return mod.write_meta(out_dir, job, mod.merge_results(out_dir, results), extra or {})


# --------------------------------------------------------------------------- local
KEY_LINE_PREFIXES = ("take ", "  CUDA", "  skipped", "loading ", "loaded ", "could not load", "falling back",
                     "recovery", "will download", "total download", "model weights", "ERROR", "GPU:", "job ",
                     "[Model Download]")


def local_env(cache: Path | None = None) -> dict[str, str]:
    """Environment for the ACE-Step subprocess: every cache and temp dir under the model cache."""
    cache = Path(cache or config.model_cache())
    tmp = cache / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({
        "HF_HOME": str(cache / "hf"),
        "HF_HUB_CACHE": str(cache / "hf" / "hub"),
        "ACESTEP_CHECKPOINTS_DIR": str(cache / "checkpoints"),
        "ACESTEP_TMPDIR": str(tmp), "TMP": str(tmp), "TEMP": str(tmp), "TMPDIR": str(tmp),
        "TORCH_HOME": str(cache / "torch"), "TRITON_CACHE_DIR": str(cache / "triton"),
        "PIP_CACHE_DIR": str(cache / "pip-cache"), "UV_CACHE_DIR": str(cache / "uv-cache"),
        "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
        "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
    })
    return env


def local_command(job_path: Path, out_dir: Path, model: str = "", steps: int = 0) -> list[str]:
    cmd = [str(config.acestep_python()), str(config.GENERATOR_SCRIPT), str(job_path), "--out", str(out_dir),
           "--zip", "", "--cache", str(config.model_cache()), "--project-root", str(config.acestep_root())]
    if model:
        cmd += ["--model", model]
    if steps:
        cmd += ["--steps", str(steps)]
    return cmd


def model_cached(model: str = "acestep-v15-turbo", cache: Path | None = None) -> bool:
    ck = Path(cache or config.model_cache()) / "checkpoints"
    parts = [model, "vae", "Qwen3-Embedding-0.6B", "acestep-5Hz-lm-1.7B"]
    return all((ck / p).is_dir() and any((ck / p).glob("*.safetensors*")) for p in parts)


def probe_local(timeout: int = 180) -> dict:
    """Ask the ACE-Step venv for torch/CUDA/GPU/acestep status (JSON). {} + error if it can't run."""
    py = config.acestep_python()
    if not py.exists():
        return {"error": f"ACE-Step venv not found: {py}"}
    try:
        r = subprocess.run([str(py), str(config.GENERATOR_SCRIPT), "--probe"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=local_env())
    except subprocess.TimeoutExpired:
        return {"error": "probe timed out"}
    line = next((l for l in reversed(r.stdout.splitlines()) if l.startswith("{")), "")
    try:
        return json.loads(line)
    except json.JSONDecodeError:
        return {"error": (r.stderr or r.stdout)[-400:]}


@dataclass
class LocalBackend:
    """Runs notebooks/colab_generate.py with the separate ACE-Step venv (keeps paattu's .venv clean)."""
    name: str = "local"
    log: Any = print          # callable(str) for progress lines
    log_file: Path | None = None

    def available(self) -> tuple[bool, str]:
        py, root = config.acestep_python(), config.acestep_root()
        if not py.exists():
            return False, f"ACE-Step venv missing ({py}); see README 'Local GPU setup'"
        if not (root / "acestep").is_dir():
            return False, f"ACE-Step checkout missing ({root})"
        gpu = config.detect_gpu()
        if not gpu.has_gpu:
            return False, "no NVIDIA GPU detected"
        cached = "model cached" if model_cached() else "model downloads on first run (~10 GB)"
        return True, f"{gpu.name} {gpu.vram_mb} MB, venv {py.parent.parent.name}, {cached}"

    use_server: bool = True   # send the job to a running `paattu server` (model stays loaded)

    def generate(self, job: dict, out_dir: Path) -> list[Path]:
        ok, why = self.available()
        if not ok:
            raise GenerationError(why)
        out_dir.mkdir(parents=True, exist_ok=True)
        log_file = self.log_file or (out_dir.parent / "local_generate.log")
        from . import server  # noqa: PLC0415

        if self.use_server and server.is_running():
            rc, tail = self._generate_via_server(job, out_dir, log_file)
        else:
            rc, tail = self._generate_subprocess(job, out_dir, log_file)
        return self._finish(job, out_dir, log_file, rc, tail)

    def _keep(self, line: str, lf, tail: list[str]) -> list[str]:
        lf.write(line + "\n")
        lf.flush()
        s = line.rstrip()
        if s.startswith(KEY_LINE_PREFIXES) or "takes generated" in s:
            self.log(s)
        return (tail + [s])[-25:]

    def _generate_subprocess(self, job: dict, out_dir: Path, log_file: Path) -> tuple[int, list[str]]:
        job_path = out_dir / "_job.json"
        job_path.write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")
        cmd = local_command(job_path, out_dir, steps=0)
        tail: list[str] = []
        with open(log_file, "w", encoding="utf-8") as lf:
            # cwd = model cache: ACE-Step writes .cache/acestep/ scratch files into the working dir
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                 encoding="utf-8", errors="replace", env=local_env(), bufsize=1,
                                 cwd=str(config.model_cache()))
            try:
                assert p.stdout is not None
                for line in p.stdout:
                    tail = self._keep(line.rstrip("\n"), lf, tail)
                rc = p.wait()
            except KeyboardInterrupt:
                p.terminate()
                raise
        job_path.unlink(missing_ok=True)
        return rc, tail

    def _generate_via_server(self, job: dict, out_dir: Path, log_file: Path) -> tuple[int, list[str]]:
        from . import server  # noqa: PLC0415

        self.log("server: sending the job to the running ACE-Step worker (no model load if it is warm)")
        rid = server.submit(job, out_dir)
        tail: list[str] = []
        with open(log_file, "w", encoding="utf-8") as lf:
            def on_line(line: str) -> None:
                nonlocal tail
                tail = self._keep(line, lf, tail)
            try:
                res = server.wait_done(rid, on_line=on_line)
            except KeyboardInterrupt:
                server.cancel(rid)
                self.log("server: cancel requested; the worker stops after the current take")
                raise
            except server.ServerError as e:
                raise GenerationError(str(e)) from e
        if res.get("status") == "error":
            tail.append(res.get("error", ""))
        return (0 if res.get("ok") else 1), tail

    def _finish(self, job: dict, out_dir: Path, log_file: Path, rc: int, tail: list[str]) -> list[Path]:
        meta_p = out_dir / "meta.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
        only = {int(i) for i in job.get("only") or []}
        try:
            from .timings import record_meta  # noqa: PLC0415

            if meta.get("generated", "") >= job.get("created", ""):  # this run's meta, not a stale one
                record_meta(meta, only or {int(t["index"]) for t in job["takes"]})
        except (OSError, ValueError, KeyError):
            pass
        files = [out_dir / t["file"] for t in meta.get("takes", []) if (out_dir / t["file"]).exists()]
        job["generation"] = {k: meta.get(k) for k in ("gpu", "vram_gb", "vram_peak_gb", "total_seconds", "load_seconds")}
        job["generation"]["server"] = bool(meta.get("server"))
        job["generation"]["fallbacks"] = {f"take_{t['index']:02d}": t.get("fallbacks", [])
                                          for t in meta.get("takes", []) + meta.get("failed", []) if t.get("fallbacks")}
        job["generation"]["failed"] = [f"take_{t['index']:02d}: {t.get('error', '')}" for t in meta.get("failed", [])]
        if not files:
            raise GenerationError(f"local generation produced no takes (exit {rc}). Last log lines:\n"
                                  + "\n".join(tail[-12:]) + f"\nFull log: {log_file}")
        for f in files:  # 48 kHz 16-bit stereo like the other backends (only the takes made now)
            if only and int(f.stem.split("_")[-1]) not in only:
                continue
            tmp = to_wav(f, f.with_name(f.stem + "_48k.wav"))
            tmp.replace(f)
        return files


# --------------------------------------------------------------------------- colab
@dataclass
class ColabBackend:
    name: str = "colab"

    def available(self) -> tuple[bool, str]:
        nb = config.NOTEBOOKS_DIR / "acestep_colab.ipynb"
        return nb.exists(), f"export job.json -> {nb.name} on a free Colab T4, then resume RUN --import takes.zip"

    def generate(self, job: dict, out_dir: Path) -> list[Path]:
        """Export only: nothing is generated locally. Returns []."""
        return []


META_NAMES = ("meta.json", "colab_meta.json")  # colab_meta.json: notebooks before v2


def read_zip_meta(zip_path: Path) -> dict | None:
    """meta.json from a takes.zip (any folder depth), or None."""
    with zipfile.ZipFile(zip_path) as z:
        for name in z.namelist():
            if Path(name).name in META_NAMES:
                return json.loads(z.read(name).decode("utf-8"))
    return None


def downloads_dir() -> Path:
    return Path(config.env("PAATTU_DOWNLOADS") or (Path.home() / "Downloads"))


def find_takes_zip(arg: Path, run_name: str) -> Path:
    """The zip given (if it exists), else from Downloads: the newest takes*.zip (or the given name)
    whose meta.json is for this run (browsers rename repeats to 'takes (1).zip'). If none matches,
    the given name in Downloads is returned so validation can explain the mismatch."""
    arg = Path(arg)
    if arg.is_file():
        return arg
    dl = downloads_dir()
    named = dl / arg.name
    cands = sorted(set(dl.glob("takes*.zip")) | ({named} if named.is_file() else set()),
                   key=lambda p: p.stat().st_mtime, reverse=True) if dl.is_dir() else []
    for c in cands:
        try:
            meta = read_zip_meta(c) or {}
        except (zipfile.BadZipFile, ValueError, OSError):
            continue
        if meta.get("job_run") == run_name:
            return c
    if named.is_file():
        return named
    found = ", ".join(c.name for c in cands[:5]) or "none"
    raise GenerationError(f"{arg} not found (also looked in {dl}; takes*.zip there: {found})")


def validate_meta(meta: dict | None, job: dict, zip_name: str = "takes.zip") -> list[str]:
    """Check a takes.zip meta.json against the run's job.json. Raises GenerationError on mismatch.
    Returns warnings (e.g. takes that failed on Colab)."""
    if not meta:
        return [f"{zip_name} has no meta.json (old notebook?); could not check that it belongs to this run"]
    run = job.get("run", "")
    if meta.get("job_run") != run:
        raise GenerationError(
            f"{zip_name} belongs to run '{meta.get('job_run')}', not '{run}'.\n"
            f"Import it into that run instead: python -m paattu resume {meta.get('job_run')} --import {zip_name}")
    if meta.get("base_seed") is not None and job.get("base_seed") is not None and meta["base_seed"] != job["base_seed"]:
        raise GenerationError(
            f"{zip_name} was made from an older job.json of this run (base seed {meta['base_seed']}, "
            f"the run's job.json has {job['base_seed']}). In Colab upload the current {run}\\job.json and generate again.")
    seeds = {int(t["index"]): int(t["seed"]) for t in job.get("takes", [])}
    for t in meta.get("takes", []):
        i = int(t["index"])
        if i not in seeds:
            raise GenerationError(f"{zip_name}: take {i} is not in the run's job.json (takes {sorted(seeds)})")
        if t.get("seed") is not None and int(t["seed"]) != seeds[i]:
            raise GenerationError(f"{zip_name}: take {i} has seed {t['seed']} but job.json says {seeds[i]}")
    warnings = [f"take_{int(t['index']):02d} failed on Colab: {t.get('error', '?')}" for t in meta.get("failed", [])]
    if not meta.get("takes") and meta.get("failed") is not None:
        raise GenerationError(f"{zip_name} contains no successful takes:\n  " + "\n  ".join(warnings or ["(none)"]))
    return warnings


def import_takes(zip_path: Path, out_dir: Path, job: dict | None = None) -> list[Path]:
    """Unpack the zip produced by the Colab notebook into takes/take_XX.wav (48 kHz wav).

    With `job` (the run's job.json) the zip's meta.json is validated first; nothing is changed in
    out_dir when validation fails."""
    import re  # noqa: PLC0415

    zip_path = Path(zip_path)
    try:
        meta = read_zip_meta(zip_path)
    except zipfile.BadZipFile:
        raise GenerationError(f"{zip_path} is not a valid zip file") from None
    if job is not None:
        validate_meta(meta, job, zip_path.name)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "_import"
    shutil.rmtree(tmp, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(tmp)
    files = sorted(p for p in tmp.rglob("*") if p.suffix.lower() in {".wav", ".flac", ".mp3"})
    if not files:
        shutil.rmtree(tmp, ignore_errors=True)
        raise GenerationError(f"no audio files in {zip_path}")
    if job is not None:  # takes that don't belong to this job.json (stray files) never mix in
        wanted = {int(t["index"]) for t in job.get("takes", [])}
        for old in out_dir.glob("take_*.wav"):
            m = re.search(r"(\d+)", old.stem)
            if not m or int(m.group(1)) not in wanted:
                old.unlink()
    out = []  # earlier takes were archived by `generate` (or are kept on purpose for a partial import)
    for i, f in enumerate(files, 1):
        m = re.search(r"(\d+)", f.stem)
        idx = int(m.group(1)) if m else i
        out.append(to_wav(f, take_path(out_dir, idx)))
    meta_file = next((p for p in tmp.rglob("*") if p.name in META_NAMES), None)
    if meta_file:
        new_meta = json.loads(meta_file.read_text(encoding="utf-8"))
        old_meta = json.loads((out_dir / "meta.json").read_text(encoding="utf-8")) if (out_dir / "meta.json").exists() else {}
        new_idx = {int(t["index"]) for t in new_meta.get("takes", []) + new_meta.get("failed", [])}
        kept = [t for t in old_meta.get("takes", []) if int(t["index"]) not in new_idx and (out_dir / t["file"]).exists()]
        new_meta["takes"] = sorted(kept + new_meta.get("takes", []), key=lambda t: int(t["index"]))
        (out_dir / "meta.json").write_text(json.dumps(new_meta, indent=2, ensure_ascii=False), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    return out


# --------------------------------------------------------------------------- selection
BACKENDS: dict[str, type] = {"hf_space": HFSpaceBackend, "local": LocalBackend, "colab": ColabBackend}
AUTO_ORDER = ["local", "hf_space", "colab"]  # display order; auto = MUSIC_BACKEND (default local)


def backend_status() -> dict[str, tuple[bool, str]]:
    return {n: BACKENDS[n]().available() for n in AUTO_ORDER}


def get_backend(name: str = "auto") -> Backend:
    """auto -> MUSIC_BACKEND (default local). hf_space / colab are only used when asked for."""
    if name == "auto":
        name = config.music_backend()
        if name == "auto":
            name = "local"
    if name not in BACKENDS:
        raise GenerationError(f"unknown backend '{name}' (auto|{'|'.join(BACKENDS)})")
    b = BACKENDS[name]()
    if name == "local":
        ok, why = b.available()
        if not ok:
            raise GenerationError(f"local backend not ready: {why}\n"
                                  "Optional alternatives: --backend hf_space  or  --backend colab")
    return b


def run_generation(run, job: dict, backend: Backend) -> list[Path]:
    run.takes_dir.mkdir(parents=True, exist_ok=True)
    job["backend"] = backend.name
    run.write_json(run.job_file, job)  # written before generating so a failed run is reproducible
    takes = backend.generate(job, run.takes_dir)
    run.write_json(run.job_file, job)  # now includes any returned seeds
    return takes


def space_api(space: str = "") -> str:
    b = HFSpaceBackend(space)
    import contextlib  # noqa: PLC0415
    import io  # noqa: PLC0415

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        b.client().view_api(print_info=True)
    return buf.getvalue()


def load_job(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
