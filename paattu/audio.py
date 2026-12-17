"""ffmpeg / ffprobe / pyloudnorm helpers shared by score, post, preview and video."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np


class FFmpegError(RuntimeError):
    pass


def run_ffmpeg(args: list[str], capture: bool = False) -> str:
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-y", *args]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise FFmpegError(f"ffmpeg failed ({p.returncode}): {' '.join(cmd)}\n{p.stderr[-2000:]}")
    return p.stderr if capture else ""


def probe(path: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise FFmpegError(f"ffprobe failed on {path}: {p.stderr}")
    return json.loads(p.stdout)


def duration(path: Path) -> float:
    return float(probe(path)["format"]["duration"])


def read_audio(path: Path) -> tuple[np.ndarray, int]:
    import soundfile as sf  # noqa: PLC0415

    data, sr = sf.read(str(path), always_2d=True, dtype="float64")
    return data, sr


def integrated_lufs(path: Path) -> float:
    import pyloudnorm as pyln  # noqa: PLC0415

    data, sr = read_audio(path)
    if data.shape[0] < int(0.5 * sr):
        return float("-inf")
    return float(pyln.Meter(sr).integrated_loudness(data))


def true_peak_db(path: Path) -> float:
    """True peak in dBTP via ffmpeg ebur128 (4x oversampled)."""
    err = run_ffmpeg(["-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], capture=True)
    m = re.findall(r"True peak:\s*\n\s*Peak:\s*(-?inf|-?[\d.]+)\s*dBFS", err)
    if not m:
        raise FFmpegError("could not parse true peak from ffmpeg output")
    v = m[-1]
    return float("-inf") if "inf" in v else float(v)


def clip_ratio(path: Path, threshold: float = 0.999) -> float:
    data, _ = read_audio(path)
    if data.size == 0:
        return 0.0
    return float(np.mean(np.abs(data) >= threshold))


def silences(path: Path, noise_db: float = -50.0, min_dur: float = 0.5) -> list[tuple[float, float]]:
    err = run_ffmpeg(["-i", str(path), "-af", f"silencedetect=noise={noise_db}dB:d={min_dur}", "-f", "null", "-"],
                     capture=True)
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*(-?[\d.]+)", err)]
    total = duration(path)
    out = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else total
        out.append((max(0.0, s), e))
    return out


def max_inner_silence(sil: list[tuple[float, float]], total: float, edge: float = 0.25) -> float:
    """Longest silence that does not touch the start or end of the file."""
    inner = [e - s for s, e in sil if s > edge and e < total - edge]
    return max(inner, default=0.0)


@dataclass
class AudioMetrics:
    duration: float
    lufs: float
    true_peak: float
    clip_ratio: float
    max_inner_silence: float
    lead_silence: float
    tail_silence: float

    def to_dict(self) -> dict:
        return {k: (round(v, 4) if isinstance(v, float) and np.isfinite(v) else v) for k, v in asdict(self).items()}


def analyze(path: Path) -> AudioMetrics:
    total = duration(path)
    sil = silences(path)
    lead = next((e for s, e in sil if s <= 0.25), 0.0)
    tail = next((total - s for s, e in sil if e >= total - 0.25), 0.0)
    return AudioMetrics(
        duration=total,
        lufs=integrated_lufs(path),
        true_peak=true_peak_db(path),
        clip_ratio=clip_ratio(path),
        max_inner_silence=max_inner_silence(sil, total),
        lead_silence=lead,
        tail_silence=tail,
    )
