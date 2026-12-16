"""Pipeline commands (lyrics, generate, score, pick, make, space-info)."""
from __future__ import annotations

from pathlib import Path

import typer

from .cli import app, console


def _todo(name: str) -> None:
    console.print(f"[yellow]{name}: not implemented yet[/]")
    raise typer.Exit(2)


@app.command()
def lyrics(brief: Path) -> None:
    """Generate + QA lyrics for BRIEF into a new run folder."""
    _todo("lyrics")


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
