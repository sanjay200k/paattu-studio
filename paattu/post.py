"""Post-processing: trim silence, fades, two-pass loudnorm, wav + mp3 export, optional demucs stems."""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import config
from .audio import duration, integrated_lufs, run_ffmpeg

TARGET_I = config.QB_TARGET_LUFS   # -14 LUFS
TARGET_TP = -1.5                   # dBTP
TARGET_LRA = 11.0


@dataclass
class Tags:
    title: str = ""
    artist: str = "paattu-studio"
    album: str = ""
    comment: str = ""
    year: str = ""

    def ffmpeg_args(self) -> list[str]:
        out = []
        for k, v in (("title", self.title), ("artist", self.artist), ("album", self.album),
                     ("comment", self.comment), ("date", self.year)):
            if v:
                out += ["-metadata", f"{k}={v}"]
        return out


def trim_silence(src: Path, dst: Path, threshold_db: float = -50.0, keep: float = 0.05) -> Path:
    """Remove leading and trailing silence (reverse trick for the tail)."""
    sr = (f"silenceremove=start_periods=1:start_threshold={threshold_db}dB:start_silence={keep}:"
          f"start_duration=0.05:detection=peak")
    run_ffmpeg(["-i", str(src), "-af", f"{sr},areverse,{sr},areverse", "-c:a", "pcm_f32le", str(dst)])
    return dst


def apply_fades(src: Path, dst: Path, fade_in: float = 0.03, fade_out: float = 2.0) -> Path:
    d = duration(src)
    fo = max(0.05, min(fade_out, d * 0.1))
    af = f"afade=t=in:st=0:d={fade_in},afade=t=out:st={max(0.0, d - fo):.3f}:d={fo:.3f}"
    run_ffmpeg(["-i", str(src), "-af", af, "-c:a", "pcm_f32le", str(dst)])
    return dst


def loudnorm_measure(src: Path, i: float = TARGET_I, tp: float = TARGET_TP, lra: float = TARGET_LRA) -> dict:
    err = run_ffmpeg(["-i", str(src), "-af", f"loudnorm=I={i}:TP={tp}:LRA={lra}:print_format=json",
                      "-f", "null", "-"], capture=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", err, flags=re.DOTALL)
    if not m:
        raise RuntimeError("could not parse loudnorm measurement")
    return json.loads(m.group(0))


def loudnorm_apply(src: Path, dst: Path, meas: dict, i: float = TARGET_I, tp: float = TARGET_TP,
                   lra: float = TARGET_LRA, sample_rate: int = 48000, extra: list[str] | None = None) -> Path:
    # LRA target must be >= measured LRA for linear mode to be possible
    lra = max(lra, float(meas.get("input_lra", 0)) + 0.1)
    af = (f"loudnorm=I={i}:TP={tp}:LRA={lra:.1f}:measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:"
          f"measured_LRA={meas['input_lra']}:measured_thresh={meas['input_thresh']}:offset={meas['target_offset']}:"
          f"linear=true:print_format=summary")
    run_ffmpeg(["-i", str(src), "-af", af, "-ar", str(sample_rate), "-c:a", "pcm_s24le", *(extra or []), str(dst)])
    return dst


def normalize(src: Path, dst: Path, tags: Tags | None = None, tmpdir: Path | None = None) -> Path:
    """Two-pass loudnorm to -14 LUFS / -1.5 dBTP; one corrective pass if still off by > 0.5 LU."""
    tmpdir = tmpdir or dst.parent
    meas = loudnorm_measure(src)
    first = tmpdir / "_ln1.wav"
    loudnorm_apply(src, first, meas)
    got = integrated_lufs(first)
    if abs(got - TARGET_I) > 0.5:
        # loudnorm fell back to dynamic mode or was peak-limited: measure again and re-apply
        meas2 = loudnorm_measure(first)
        second = tmpdir / "_ln2.wav"
        loudnorm_apply(first, second, meas2)
        first.unlink(missing_ok=True)
        first = second
    run_ffmpeg(["-i", str(first), "-c:a", "pcm_s24le", *(tags.ffmpeg_args() if tags else []), str(dst)])
    first.unlink(missing_ok=True)
    return dst


def to_mp3(src: Path, dst: Path, bitrate: str = "320k", tags: Tags | None = None) -> Path:
    run_ffmpeg(["-i", str(src), "-c:a", "libmp3lame", "-b:a", bitrate, "-id3v2_version", "3",
                *(tags.ffmpeg_args() if tags else []), str(dst)])
    return dst


def master(src: Path, out_dir: Path, tags: Tags | None = None, name: str = "final",
           fade_in: float = 0.03, fade_out: float = 2.0) -> dict[str, Path]:
    """src -> out_dir/{name}.wav (48 kHz 24-bit) + {name}.mp3 (320k)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_dir) as td:
        t = Path(td)
        trimmed = trim_silence(src, t / "trim.wav")
        faded = apply_fades(trimmed, t / "fade.wav", fade_in, fade_out)
        wav = normalize(faded, out_dir / f"{name}.wav", tags, t)
    mp3 = to_mp3(wav, out_dir / f"{name}.mp3", "320k", tags)
    return {"wav": wav, "mp3": mp3}


# --------------------------------------------------------------------------- stems
def demucs_available() -> bool:
    return importlib.util.find_spec("demucs") is not None


def split_stems(src: Path, out_dir: Path, model: str = "htdemucs") -> dict[str, Path]:
    """demucs --two-stems=vocals -> {'vocals': ..., 'no_vocals': ...}."""
    if not demucs_available():
        raise RuntimeError("demucs not installed (see requirements-gpu.txt)")
    tmp = out_dir / "_demucs"
    cmd = [sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", model, "-o", str(tmp), str(src)]
    if not config.detect_gpu().torch_cuda:
        cmd[3:3] = ["-d", "cpu"]
    subprocess.run(cmd, check=True)
    base = tmp / model / src.stem
    out = {}
    for stem in ("vocals", "no_vocals"):
        dst = out_dir / f"stem_{stem}.wav"
        shutil.move(str(base / f"{stem}.wav"), dst)
        out[stem] = dst
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def rebalance(vocals: Path, backing: Path, dst: Path, vocal_gain_db: float = 0.0) -> Path:
    run_ffmpeg(["-i", str(vocals), "-i", str(backing), "-filter_complex",
                f"[0]volume={vocal_gain_db}dB[v];[v][1]amix=inputs=2:normalize=0:duration=longest",
                "-c:a", "pcm_f32le", str(dst)])
    return dst
