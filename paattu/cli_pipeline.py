"""Pipeline commands (lyrics, generate, score, pick, make, space-info)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import typer

from .brief import load_brief
from .cli import _fail, app, console
from .runs import Run, create_run, open_run


def _todo(name: str) -> None:
    console.print(f"[yellow]{name}: not implemented yet[/]")
    raise typer.Exit(2)


def _open_in_editor(path: Path) -> None:
    try:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            import subprocess  # noqa: PLC0415

            subprocess.Popen(["xdg-open" if sys.platform.startswith("linux") else "open", str(path)])
    except Exception as e:
        console.print(f"[yellow]Could not open editor ({e}); edit {path} manually.[/]")


def _wait_for_paste(prompt_path: Path, response_path: Path) -> None:
    console.print(
        "\n[bold]Manual lyrics mode[/] (no LLM key found).\n"
        f"1. Open [cyan]{prompt_path}[/] and paste it into any free chatbot.\n"
        f"2. Paste the full reply into [cyan]{response_path}[/] and save.\n"
    )
    _open_in_editor(prompt_path)
    _open_in_editor(response_path)
    while True:
        typer.prompt("Press Enter when response.txt is saved", default="", show_default=False)
        if response_path.read_text(encoding="utf-8").strip():
            return
        console.print("[yellow]response.txt is still empty.[/]")


def print_qa(rep) -> None:
    for e in rep.errors:
        console.print(f"  [red]ERROR[/] {e}")
    for w in rep.warnings:
        console.print(f"  [yellow]warn[/]  {w}")
    console.print("[green]Lyrics QA passed[/]" if rep.ok else "[red]Lyrics QA FAILED[/]")


def do_lyrics(brief_path: Path, backend: str = "auto", open_editor: bool = True) -> Run:
    from .lyrics import LyricsBackendError, generate_lyrics, save_lyrics  # noqa: PLC0415
    from .lyrics_qa import qa_run  # noqa: PLC0415

    try:
        brief = load_brief(brief_path)
    except Exception as e:
        _fail(f"invalid brief {brief_path}:\n{e}")
    run = create_run(brief, brief_path)
    console.print(f"Run folder: [cyan]{run.path}[/]")
    if brief.instrumental:
        console.print("Instrumental preset - lyrics skipped.")
        return run
    try:
        lyr = generate_lyrics(brief, run.path, backend=backend, wait_for_paste=_wait_for_paste)
    except LyricsBackendError as e:
        _fail(str(e))
    save_lyrics(lyr, run.lyrics_ta, run.lyrics_tanglish, run.lyrics_meta)
    console.print(f"Lyrics written by [bold]{lyr.backend}[/]: {run.lyrics_ta.name}, {run.lyrics_tanglish.name}")
    rep = qa_run(run, brief)
    print_qa(rep)
    if open_editor:
        _open_in_editor(run.lyrics_ta)
        _open_in_editor(run.lyrics_tanglish)
        console.print("Edit the lyrics files if needed; QA re-runs automatically before generation.")
    return run


@app.command()
def lyrics(
    brief: Path = typer.Argument(..., help="Brief YAML file"),
    backend: str = typer.Option("auto", help="auto|gemini|groq|ollama|manual"),
    open_editor: bool = typer.Option(True, "--open/--no-open", help="Open lyrics in the default editor"),
) -> None:
    """Generate + QA lyrics for BRIEF into a new run folder."""
    run = do_lyrics(brief, backend, open_editor)
    console.print(f"\nNext: [bold]python -m paattu generate {run.path}[/]")


@app.command()
def generate(run: Path, takes: int = 4, backend: str = "auto") -> None:
    """Generate N takes for RUN."""
    _todo("generate")


@app.command()
def score(run: Path) -> None:
    """Score and rank the takes of RUN."""
    _todo("score")


@app.command()
def pick(run: Path, take: int) -> None:
    """Pick TAKE and produce final files."""
    _todo("pick")


@app.command()
def make(brief: Path) -> None:
    """Full pipeline end to end."""
    _todo("make")


@app.command("space-info")
def space_info(space: str = "") -> None:
    """Print the Hugging Face Space API."""
    _todo("space-info")
