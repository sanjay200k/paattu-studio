"""Preview (short + watermarked) and final export using ffmpeg directly.
Needs ffmpeg on PATH: Windows -> winget install ffmpeg | Mac -> brew install ffmpeg | Linux -> apt install ffmpeg
"""
import shutil
import subprocess
import tempfile
from pathlib import Path
from . import config


def _ffmpeg(*args):
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg not found. Install it and try again.")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("ffmpeg error:\n" + r.stderr)


def find_raw(order_dir: Path):
    for ext in (".wav", ".mp3", ".flac", ".m4a", ".ogg"):
        p = order_dir / f"raw{ext}"
        if p.exists():
            return p
    raise SystemExit(f"No raw audio in {order_dir}. Save the generated song as raw.mp3 / raw.wav")


def make_preview(order_dir: Path):
    src = find_raw(order_dir)
    out = order_dir / "preview.mp3"
    dur = config.PREVIEW_SECONDS
    every = config.WATERMARK_EVERY_SEC
    song = f"[0:a]atrim=0:{dur},afade=t=in:d=0.3,afade=t=out:st={dur-1.5}:d=1.5[s]"

    if config.VOICE_TAG_FILE.exists():
        # pad voice tag to `every` seconds, loop it under the song
        with tempfile.TemporaryDirectory() as tmp:
            padded = Path(tmp) / "tag.wav"
            _ffmpeg("-i", str(config.VOICE_TAG_FILE), "-af", f"adelay=2000|2000,apad=whole_dur={every}",
                    "-t", str(every), str(padded))
            _ffmpeg("-i", str(src), "-stream_loop", "-1", "-i", str(padded),
                    "-filter_complex", f"{song};[1:a]atrim=0:{dur},volume=0.9[t];[s][t]amix=2:duration=first:normalize=0",
                    "-b:a", "96k", str(out))
    else:
        beep = (f"sine=f=880:d={dur},volume='if(gte(t,2)*lt(mod(t-2,{every}),0.35),0.25,0)':eval=frame[b]")
        _ffmpeg("-i", str(src), "-filter_complex",
                f"{song};{beep};[s][b]amix=2:duration=first:normalize=0", "-b:a", "96k", str(out))
    return out


def make_final(order_dir: Path, title: str):
    src = find_raw(order_dir)
    out = order_dir / "final.mp3"
    _ffmpeg("-i", str(src), "-af", "afade=t=in:d=0.2,loudnorm=I=-14:TP=-1.5",
            "-b:a", "256k", "-metadata", f"title={title}", "-metadata", f"artist={config.BRAND}", str(out))
    return out
