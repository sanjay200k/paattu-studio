"""Delivery folder for a paid order: RUN/deliver/ with the files to send and ready WhatsApp messages."""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

LICENCE_LINE = "Licence: for personal use and your own channel / social media."

# what goes into deliver/ (source name in final/ -> shown to the customer as)
FULL_FILES = [
    ("final.mp3", "full song (MP3)"),
    ("video_9x16.mp4", "lyric video for Reels / Status / Shorts"),
    ("video_16x9.mp4", "lyric video for YouTube / TV"),
]
LYRIC_FILES = [("lyrics.ta.txt", "lyrics in Tamil"), ("lyrics.tanglish.txt", "lyrics in Tanglish")]


@dataclass
class Delivery:
    folder: Path
    copied: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


def _who(brief) -> str:
    return brief.recipient_name or brief.title or "your"


def whatsapp_message(brief, files: list[tuple[str, str]]) -> str:
    """The message sent with the full files, after payment (Tanglish)."""
    name = _who(brief)
    occasion = brief.occasion or brief.preset
    lines = [f"Hi! {name}-kaaga {occasion} paattu ready 🎉" if brief.recipient_name
             else f"Hi! Unga {occasion} music ready 🎉", ""]
    lines.append("Indha files anuppirukken:")
    lines += [f"{i}. {f} - {what}" for i, (f, what) in enumerate(files, 1)]
    lines += ["",
              LICENCE_LINE,
              "Resell panna koodaadhu, vera yaarukkum vikka koodaadhu.",
              "",
              "Kettu paathutu eppadi irukkunu sollunga. Romba thanks! 🙏"]
    return "\n".join(lines) + "\n"


def preview_message(brief, seconds: int = 20) -> str:
    """The message sent with preview.mp3, before payment (Tanglish)."""
    name = _who(brief)
    who = f"{name}-kaaga " if brief.recipient_name else ""
    return "\n".join([
        f"Hi! {who}paattu ready 🎶",
        f"Idhu {seconds} second preview (preview.mp3). Idhula watermark sound irukkum, full song-la irukkaadhu.",
        "",
        "Pidichirundha payment pannunga. Payment vandhadhum anuppuven:",
        "- full song (MP3)",
        "- 2 lyric videos (Reels/Status size and YouTube size)",
        "- lyrics",
        "",
        "Edhavadhu maathanumna ippove sollunga.",
    ]) + "\n"


def build_delivery(run, overwrite: bool = True) -> Delivery:
    """Copy the files to send into RUN/deliver/ and write whatsapp_message.txt + preview_message.txt.
    Raises FileNotFoundError when the run has not been picked (no final/final.mp3)."""
    fd = run.final_dir
    if not (fd / "final.mp3").exists():
        raise FileNotFoundError(f"no {fd / 'final.mp3'}: pick a take first (python -m paattu pick RUN N)")
    brief = run.brief()
    out = run.path / "deliver"
    if out.exists() and overwrite:
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    d = Delivery(out)
    sent: list[tuple[str, str]] = []
    for name, what in FULL_FILES + ([] if brief.instrumental else LYRIC_FILES):
        src = fd / name
        if not src.exists():
            src = run.path / name  # lyrics also live in the run folder
        if src.exists():
            shutil.copy2(src, out / name)
            d.copied.append(name)
            sent.append((name, what))
        elif not name.startswith("lyrics.tanglish"):  # Tanglish is optional
            d.missing.append(name)
    if (fd / "preview.mp3").exists():
        shutil.copy2(fd / "preview.mp3", out / "preview.mp3")
        d.copied.append("preview.mp3")
    else:
        d.missing.append("preview.mp3")
    (out / "whatsapp_message.txt").write_text(whatsapp_message(brief, sent), encoding="utf-8")
    (out / "preview_message.txt").write_text(preview_message(brief), encoding="utf-8")
    d.copied += ["whatsapp_message.txt", "preview_message.txt"]
    return d
