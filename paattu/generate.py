"""Music generation with ACE-Step 1.5 (MIT) through pluggable backends.

auto order: hf_space -> local -> colab
  hf_space  gradio_client against the ACE-Step Space (ACESTEP_SPACE, data/acestep_space_map.yaml)
  local     the acestep package on this machine's GPU (low-VRAM settings under 8 GB)
  colab     writes job.json + notebook; import the returned zip with --import
"""
from __future__ import annotations

import importlib.util
import json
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
DEFAULT_MODEL = {"hf_space": "acestep-v15-xl-turbo", "local": "acestep-v15-turbo",
                 "colab": "acestep-v15-xl-turbo"}  # colab_generate.py falls back to turbo on small GPUs / OOM
MODEL_TAGS = {"inst": "[Instrumental]", "pre-chorus": "[Pre-Chorus]"}


class GenerationError(RuntimeError):
    pass


# --------------------------------------------------------------------------- job
def caption_for(brief: Brief) -> str:
    p = brief.preset_obj
    parts = [p.style_tags, brief.mood]
    if brief.vocal != "none":
        parts.append(f"clear {brief.vocal} tamil vocals, tamil lyrics")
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
              model: str = "acestep-v15-turbo") -> dict[str, Any]:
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
        "caption": caption_for(brief),
        "instrumental": brief.instrumental,
        "vocal_language": "unknown" if brief.instrumental else "ta",
        "duration": brief.target_seconds,
        "bpm": brief.effective_bpm,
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
        mapping = yaml.safe_load(SPACE_MAP.read_text(encoding="utf-8"))
        client = self.client()
        ret = mapping.get("returns", {})
        out: list[Path] = []
        for take in job["takes"]:
            kw = self.build_kwargs(job, take, mapping)
            try:
                result = client.predict(api_name=mapping["api_name"], **kw)
            except Exception as e:
                raise GenerationError(f"Space call failed for take {take['index']}: {e}") from e
            audio = result[ret.get("audio", 0)] if isinstance(result, (list, tuple)) else result
            if isinstance(audio, dict):
                audio = audio.get("path") or audio.get("value")
            if not audio:
                raise GenerationError(f"Space returned no audio for take {take['index']}: {str(result)[:300]}")
            if isinstance(result, (list, tuple)) and "seed" in ret:
                take["returned_seed"] = str(result[ret["seed"]])
            out.append(to_wav(Path(audio), take_path(out_dir, take["index"])))
        return out


# --------------------------------------------------------------------------- local
@dataclass
class LocalBackend:
    name: str = "local"

    def available(self) -> tuple[bool, str]:
        if importlib.util.find_spec("acestep") is None:
            return False, "acestep not installed (see requirements-gpu.txt)"
        gpu = config.detect_gpu()
        if not gpu.torch_cuda:
            return False, "acestep installed but torch CUDA unavailable"
        mode = "low-VRAM: DiT-only, CPU offload, int8" if gpu.low_vram else "full"
        return True, f"{gpu.name} {gpu.vram_mb} MB ({mode})"

    def generate(self, job: dict, out_dir: Path) -> list[Path]:
        ok, why = self.available()
        if not ok:
            raise GenerationError(why)
        from acestep.handler import AceStepHandler  # noqa: PLC0415
        from acestep.inference import GenerationConfig, GenerationParams, generate_music  # noqa: PLC0415
        from acestep.llm_inference import LLMHandler  # noqa: PLC0415

        low = config.detect_gpu().low_vram
        dit = AceStepHandler()
        init_kw: dict[str, Any] = {"project_root": config.env("ACESTEP_ROOT", str(config.ROOT)),
                                   "config_path": job.get("model", "acestep-v15-turbo"), "device": "cuda"}
        if low:
            init_kw |= {"offload_to_cpu": True, "quantization": "int8_weight_only"}
        try:
            dit.initialize_service(**init_kw)
        except TypeError:  # older signature without quantization
            init_kw.pop("quantization", None)
            dit.initialize_service(**init_kw)
        llm = LLMHandler()  # not initialised: DiT-only mode (required under ~6 GB VRAM)
        tmp = out_dir / "_raw"
        tmp.mkdir(parents=True, exist_ok=True)
        out: list[Path] = []
        for take in job["takes"]:
            params = GenerationParams(
                caption=job["caption"], lyrics=take["lyrics"], instrumental=job["instrumental"],
                vocal_language=job["vocal_language"], bpm=job["bpm"], duration=job["duration"],
                timesignature=job["timesignature"], inference_steps=job["inference_steps"],
                shift=job["shift"], seed=take["seed"], thinking=False,
                use_cot_metas=False, use_cot_caption=False, use_cot_language=False,
            )
            cfg = GenerationConfig(batch_size=1, use_random_seed=False, seeds=[take["seed"]], audio_format="wav")
            res = generate_music(dit, llm, params, cfg, save_dir=str(tmp))
            if not res.success or not res.audios:
                raise GenerationError(f"local generation failed for take {take['index']}: {res.error}")
            out.append(to_wav(Path(res.audios[0]["path"]), take_path(out_dir, take["index"])))
        shutil.rmtree(tmp, ignore_errors=True)
        return out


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
    for old in out_dir.glob("take_*.wav"):  # don't mix with takes from an earlier attempt
        old.unlink()
    out = []
    for i, f in enumerate(files, 1):
        m = re.search(r"(\d+)", f.stem)
        idx = int(m.group(1)) if m else i
        out.append(to_wav(f, take_path(out_dir, idx)))
    meta_file = next((p for p in tmp.rglob("*") if p.name in META_NAMES), None)
    if meta_file:
        shutil.copy2(meta_file, out_dir / "meta.json")
    shutil.rmtree(tmp, ignore_errors=True)
    return out


# --------------------------------------------------------------------------- selection
BACKENDS: dict[str, type] = {"hf_space": HFSpaceBackend, "local": LocalBackend, "colab": ColabBackend}
AUTO_ORDER = ["hf_space", "local", "colab"]


def backend_status() -> dict[str, tuple[bool, str]]:
    return {n: BACKENDS[n]().available() for n in AUTO_ORDER}


def get_backend(name: str = "auto") -> Backend:
    if name != "auto":
        if name not in BACKENDS:
            raise GenerationError(f"unknown backend '{name}' (auto|{'|'.join(BACKENDS)})")
        return BACKENDS[name]()
    for n in AUTO_ORDER:
        b = BACKENDS[n]()
        if b.available()[0]:
            return b
    raise GenerationError("no music backend available")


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
