"""20-second watermarked preview (beep or voice tag every N seconds), 96k mp3."""
from __future__ import annotations

from pathlib import Path

from . import config
from .audio import duration, run_ffmpeg

VOICE_TAG = config.TEMPLATES_DIR / "voice_tag.wav"


def default_start(total: float, length: float, chorus_at: float | None = None) -> float:
    if chorus_at is not None:
        return max(0.0, min(chorus_at, total - length))
    if total <= length * 2:
        return 0.0
    return round(min(total * 0.25, total - length), 2)


def make_preview(src: Path, dst: Path, length: float = 20.0, start: float | None = None,
                 interval: float = 6.0, tag: Path | None = None, chorus_at: float | None = None,
                 bitrate: str = "96k", tag_volume_db: float = -6.0) -> Path:
    total = duration(src)
    length = min(length, total)
    start = default_start(total, length, chorus_at) if start is None else start
    tag = tag if tag is not None else (VOICE_TAG if VOICE_TAG.exists() else None)
    fade = min(1.5, length / 4)
    music = (f"[0]atrim=start={start}:duration={length},asetpts=PTS-STARTPTS,"
             f"afade=t=in:d=0.5,afade=t=out:st={length - fade:.3f}:d={fade:.3f},aresample=44100[m]")
    n = max(1, int((length - 0.5) // interval) + 1)  # first tag at 0.5 s, then every `interval`
    delays = [int((0.5 + k * interval) * 1000) for k in range(n) if 0.5 + k * interval < length]
    inputs = ["-i", str(src)]
    if tag:
        inputs += ["-i", str(tag)]
        split = f"[1]aresample=44100,aformat=channel_layouts=stereo,volume={tag_volume_db}dB,asplit={len(delays)}" + \
                "".join(f"[t{k}]" for k in range(len(delays)))
    else:
        inputs += ["-f", "lavfi", "-i", "sine=f=1000:d=0.35:sample_rate=44100"]
        split = (f"[1]afade=t=in:d=0.02,afade=t=out:st=0.3:d=0.05,aformat=channel_layouts=stereo,"
                 f"volume={tag_volume_db}dB,asplit={len(delays)}" + "".join(f"[t{k}]" for k in range(len(delays))))
    delayed = ";".join(f"[t{k}]adelay={d}|{d}[d{k}]" for k, d in enumerate(delays))
    mix_in = "[m]" + "".join(f"[d{k}]" for k in range(len(delays)))
    graph = (f"{music};{split};{delayed};{mix_in}amix=inputs={len(delays) + 1}:normalize=0:duration=first,"
             f"alimiter=limit=0.89[out]")
    dst.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg([*inputs, "-filter_complex", graph, "-map", "[out]", "-t", f"{length}", "-c:a", "libmp3lame",
                "-b:a", bitrate, "-metadata", "comment=PREVIEW - watermarked", str(dst)])
    return dst
