"""Paths, environment (.env) and hardware detection."""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
PRESETS_DIR = ROOT / "presets"
BRIEFS_DIR = ROOT / "briefs"
DATA_DIR = ROOT / "data"
TEMPLATES_DIR = ROOT / "templates"
ASSETS_DIR = ROOT / "assets"
FONTS_DIR = ASSETS_DIR / "fonts"
NOTEBOOKS_DIR = ROOT / "notebooks"
RUNS_DIR = ROOT / "runs"

load_dotenv(ROOT / ".env")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # Windows without Developer Mode

# Local ACE-Step (separate venv next to the project, everything on the project drive)
WORKSPACE = ROOT.parent
GENERATOR_SCRIPT = NOTEBOOKS_DIR / "colab_generate.py"  # shared with the Colab notebook


def _path_env(name: str, default: Path) -> Path:
    v = (os.getenv(name) or "").strip()
    return Path(v) if v else default


def acestep_root() -> Path:
    return _path_env("ACESTEP_ROOT", WORKSPACE / "ACE-Step-1.5")


def acestep_python() -> Path:
    venv = _path_env("ACESTEP_VENV", WORKSPACE / "acestep-venv")
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def model_cache() -> Path:
    return _path_env("PAATTU_MODEL_CACHE", WORKSPACE / "model_cache")


def music_backend() -> str:
    return (os.getenv("MUSIC_BACKEND") or "local").strip().lower() or "local"


LENGTH_SECONDS = {"intro": 15, "short": 60, "full": 180}

# Quality bar (see README)
QB_MIN_RECALL = 0.70
QB_TARGET_LUFS = -14.0
QB_LUFS_TOL = 1.0
QB_MAX_TRUE_PEAK = -1.0
QB_MAX_INNER_SILENCE = 2.0


def env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


@dataclass
class GPUInfo:
    name: str | None = None
    vram_mb: int = 0
    torch_cuda: bool = False
    torch_version: str | None = None

    @property
    def has_gpu(self) -> bool:
        return self.vram_mb > 0

    @property
    def low_vram(self) -> bool:
        return self.vram_mb < 8192


@lru_cache(maxsize=1)
def detect_gpu() -> GPUInfo:
    info = GPUInfo()
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=15,
            ).stdout.strip().splitlines()
            if out:
                name, mem = [x.strip() for x in out[0].split(",")]
                info.name, info.vram_mb = name, int(float(mem))
        except Exception:
            pass
    try:
        import torch  # noqa: PLC0415

        info.torch_version = torch.__version__
        info.torch_cuda = bool(torch.cuda.is_available())
    except Exception:
        pass
    return info


def whisper_settings() -> tuple[str, str, str]:
    """(model_size, device, compute_type) based on hardware and WHISPER_MODEL."""
    gpu = detect_gpu()
    choice = env("WHISPER_MODEL", "auto").lower()
    # ctranslate2 needs cuBLAS/cuDNN DLLs for CUDA; only trust it when torch CUDA works
    # (which ships those DLLs) or the user forces WHISPER_DEVICE=cuda.
    dev = env("WHISPER_DEVICE", "auto").lower()
    cuda = dev == "cuda" or (dev == "auto" and gpu.torch_cuda and _ctranslate2_cuda())
    if choice == "auto":
        choice = "medium" if cuda and gpu.vram_mb >= 6000 else "small"
    if cuda:
        return choice, "cuda", "float16"
    return choice, "cpu", "int8"


def _ctranslate2_cuda() -> bool:
    try:
        import ctranslate2  # noqa: PLC0415

        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


def ffmpeg_ok() -> bool:
    return shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def setup_console() -> None:
    """Make Tamil print correctly on Windows terminals: UTF-8 streams + UTF-8 console code page."""
    import sys  # noqa: PLC0415

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass
    if sys.platform == "win32":
        try:
            import ctypes  # noqa: PLC0415

            ctypes.windll.kernel32.SetConsoleOutputCP(65001)  # type: ignore[attr-defined]
        except Exception:
            pass
