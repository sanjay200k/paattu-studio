"""Play a take in the system's music player and ask for a 1-5 rating (python -m paattu listen)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import typer


def play(path: Path) -> None:
    """Open the file in the default player and return at once (the rating prompt follows)."""
    try:
        if sys.platform == "win32":
            os.startfile(str(path))  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        typer.echo(f"  could not open a player ({e}); play the file yourself: {path}")


def parse_rating(text: str) -> int | None:
    """'' -> None (skip); '1'..'5' -> int; anything else -> ValueError."""
    t = text.strip()
    if not t:
        return None
    if t.isdigit() and 1 <= int(t) <= 5:
        return int(t)
    raise ValueError(t)


def ask_rating(label: str) -> int | None:
    while True:
        answer = typer.prompt(label, default="", show_default=False)
        try:
            return parse_rating(answer)
        except ValueError:
            typer.echo("  type a number from 1 to 5, or press Enter to skip")
