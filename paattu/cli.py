"""Typer CLI: python -m paattu <command>."""
from __future__ import annotations

import platform
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from . import config
from .brief import Brief, save_brief, slugify
from .presets import list_preset_names, load_all

config.setup_console()  # UTF-8 output so Tamil prints on Windows terminals

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Tamil song pipeline: brief -> lyrics -> music -> final files.")
console = Console()


def _fail(msg: str, code: int = 1) -> None:
    console.print(f"[bold red]ERROR:[/] {msg}")
    raise typer.Exit(code)


# --------------------------------------------------------------------------- doctor
@app.command()
def doctor(probe: bool = typer.Option(True, "--probe/--no-probe",
                                      help="Start the ACE-Step venv to check torch CUDA + ACE-Step (takes ~20 s)")) -> None:
    """Check python, ffmpeg, GPU, API keys, the local ACE-Step install and available backends."""
    t = Table(title="paattu doctor", show_lines=False)
    t.add_column("check")
    t.add_column("status")
    t.add_column("detail")

    def row(name: str, ok: bool | None, detail: str) -> None:
        mark = "[green]OK[/]" if ok else ("[yellow]--[/]" if ok is None else "[red]MISSING[/]")
        t.add_row(name, mark, detail)

    py_ok = sys.version_info[:2] >= (3, 11)
    row("python", py_ok, f"{platform.python_version()} ({sys.executable})")
    row("ffmpeg/ffprobe", config.ffmpeg_ok(), "on PATH" if config.ffmpeg_ok() else "install ffmpeg and add to PATH")

    gpu = config.detect_gpu()
    row("gpu", gpu.has_gpu or None, f"{gpu.name} {gpu.vram_mb} MB" if gpu.has_gpu else "no NVIDIA GPU detected")
    row("torch in .venv", (gpu.torch_cuda or None) if gpu.torch_version else None,
        f"{gpu.torch_version} cuda={gpu.torch_cuda}" if gpu.torch_version
        else "not installed (fine: generation uses the separate ACE-Step venv)")
    _local_rows(row, probe)
    ws = config.whisper_settings()
    row("whisper", _has("faster_whisper"), f"model={ws[0]} device={ws[1]} compute={ws[2]}")

    for key in ("GEMINI_API_KEY", "GROQ_API_KEY", "HF_TOKEN"):
        row(key, bool(config.env(key)) or None, "set" if config.env(key) else "not set")

    from .lyrics import available_backends as lyr_avail  # noqa: PLC0415
    row("lyrics backends", True, ", ".join(lyr_avail()))
    from .generate import backend_status  # noqa: PLC0415
    for name, (ok, detail) in backend_status().items():
        row(f"music: {name}", ok or None, detail)
    row("demucs (stems)", _has("demucs") or None, "installed" if _has("demucs") else "optional, see requirements-gpu.txt")
    font = config.FONTS_DIR / "NotoSansTamil-Regular.ttf"
    row("tamil font", font.exists() or None, str(font) if font.exists() else "downloaded on first video render")
    enc = (getattr(sys.stdout, "encoding", "") or "?").lower()
    row("terminal", enc.replace("-", "") == "utf8" or None, f"stdout encoding {enc}")
    console.print(t)
    console.print(
        "Tip (Windows): if Tamil shows as boxes or ????, run [bold]chcp 65001[/] in the terminal first and use a "
        "font with Tamil glyphs (e.g. [bold]Nirmala UI[/]) in the terminal settings. "
        "Use [bold]--no-preview-text[/] to print only file paths instead of lyrics."
    )


def _local_rows(row, probe: bool) -> None:
    from .generate import model_cached, probe_local  # noqa: PLC0415

    py, root, cache = config.acestep_python(), config.acestep_root(), config.model_cache()
    row("MUSIC_BACKEND", True, config.music_backend())
    row("ACE-Step venv", py.exists(), str(py) if py.exists() else f"missing: {py} (README: Local GPU setup)")
    row("ACE-Step checkout", (root / "acestep").is_dir(), str(root))
    if py.exists() and probe:
        info = probe_local()
        if info.get("error"):
            row("ACE-Step probe", False, info["error"])
        else:
            row("torch CUDA (ACE-Step venv)", bool(info.get("cuda_ok")),
                f"torch {info.get('torch')} (CUDA {info.get('torch_cuda_build')}), python {info.get('python')}"
                + ("" if info.get("cuda_ok") else f" {info.get('torch_error', 'CUDA not available')}"))
            if info.get("gpu"):
                row("GPU (torch)", True, f"{info['gpu']}, compute {info.get('compute_capability')}")
                row("VRAM", True, f"{info.get('vram_gb')} GB total, {info.get('vram_free_gb')} GB free now"
                    + (" (close browsers/Discord to free more)" if (info.get('vram_free_gb') or 9) < 3 else ""))
            row("ACE-Step import", bool(info.get("acestep_ok")),
                "OK" if info.get("acestep_ok") else info.get("acestep_error", "failed"))
    elif py.exists():
        row("ACE-Step probe", None, "skipped (--no-probe)")
    cached = model_cached()
    row("model cached (2B turbo)", cached or None, "yes" if cached else "no: downloads ~10 GB on first generate")
    row("model cache path", cache.exists() or None, str(cache))


def _has(mod: str) -> bool:
    import importlib.util  # noqa: PLC0415

    return importlib.util.find_spec(mod) is not None


# --------------------------------------------------------------------------- presets
@app.command("presets")
def presets_cmd() -> None:
    """List available presets."""
    t = Table(title="presets")
    for c in ("name", "bpm", "default", "instr", "structure", "style tags"):
        t.add_column(c, overflow="fold")
    for p in load_all():
        t.add_row(p.name, str(p.bpm), p.default_length, "yes" if p.instrumental else "", " ".join(p.structure), p.style_tags)
    console.print(t)


# --------------------------------------------------------------------------- new-brief
@app.command("new-brief")
def new_brief() -> None:
    """Interactive questions -> briefs/<slug>.yaml."""
    names = list_preset_names()
    console.print("Presets: " + ", ".join(names))
    preset = typer.prompt("Preset", default="birthday")
    while preset not in names:
        preset = typer.prompt(f"Unknown preset. Choose from {names}")
    from .presets import load_preset  # noqa: PLC0415

    p = load_preset(preset)
    data: dict = {"preset": preset}
    if p.instrumental:
        data["title"] = typer.prompt("Title")
        data["occasion"] = typer.prompt("Use / occasion", default="background music")
        data["mood"] = typer.prompt("Mood", default="positive")
    else:
        data["recipient_name"] = typer.prompt("Recipient name")
        tn = typer.prompt("Name in Tamil script, e.g. பிரியா (optional, blank = auto)", default="", show_default=False)
        if tn.strip():
            data["tamil_name"] = tn.strip()
        data["pronunciation"] = typer.prompt("Pronunciation hint", default=data["recipient_name"])
        data["occasion"] = typer.prompt("Occasion", default=preset)
        data["relationship"] = typer.prompt("Relationship (to the buyer)", default="friend")
        data["memories"] = [typer.prompt(f"Memory {i}") for i in (1, 2, 3)]
        data["mood"] = typer.prompt("Mood", default="happy")
        data["language"] = typer.prompt("Language (tamil/tanglish/both)", default="both")
        data["vocal"] = typer.prompt("Vocal (male/female)", default="female")
    data["length"] = typer.prompt("Length (intro/short/full)", default=p.default_length)
    bpm = typer.prompt("BPM override (blank = preset)", default="", show_default=False)
    if bpm.strip():
        data["bpm"] = int(bpm)
    try:
        brief = Brief.model_validate(data)
    except Exception as e:  # pydantic ValidationError
        _fail(str(e))
    out = config.BRIEFS_DIR / f"{slugify(brief.slug)}.yaml"
    save_brief(brief, out)
    console.print(f"[green]Saved[/] {out}")


# Commands for later milestones are registered from their own section below.
from . import cli_pipeline  # noqa: E402,F401  (registers lyrics/generate/score/pick/make/space-info)
