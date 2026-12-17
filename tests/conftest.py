import shutil
import subprocess
from pathlib import Path

import pytest

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not on PATH")


def make_wav(path: Path, graph: str, inputs: list[str]) -> Path:
    """Build a wav with ffmpeg lavfi sources. inputs are lavfi source strings."""
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    for src in inputs:
        args += ["-f", "lavfi", "-i", src]
    args += ["-filter_complex", graph, "-ar", "48000", "-ac", "2", str(path)] if graph else ["-ar", "48000", "-ac", "2", str(path)]
    subprocess.run(args, check=True)
    return path


@pytest.fixture
def sine_wav(tmp_path):
    """10 s 440 Hz tone, about -27 dBFS peak (ffmpeg sine is -18 dBFS, -6 dB, -3 dB stereo upmix)."""
    return make_wav(tmp_path / "sine.wav", "[0]volume=-6dB", ["sine=f=440:d=10:sample_rate=48000"])


@pytest.fixture
def padded_wav(tmp_path):
    """1.5 s silence + 8 s tone + 3 s silence (inside gap) + 6 s tone + 2 s silence."""
    return make_wav(
        tmp_path / "padded.wav",
        "[0]aformat=channel_layouts=stereo[a];[1]aformat=channel_layouts=stereo[b];"
        "[2]aformat=channel_layouts=stereo[c];[3]aformat=channel_layouts=stereo[d];"
        "[4]aformat=channel_layouts=stereo[e];[a][b][c][d][e]concat=n=5:v=0:a=1",
        ["anullsrc=r=48000:cl=stereo:d=1.5", "sine=f=440:d=8:sample_rate=48000",
         "anullsrc=r=48000:cl=stereo:d=3", "sine=f=660:d=6:sample_rate=48000",
         "anullsrc=r=48000:cl=stereo:d=2"],
    )


@pytest.fixture
def hot_wav(tmp_path):
    """Sine boosted +30 dB: hard-clips at full scale when written as 16-bit."""
    return make_wav(tmp_path / "hot.wav", "[0]volume=30dB", ["sine=f=220:d=4:sample_rate=48000"])


TAMIL_OK = """[intro]

[verse]
கல்லூரி கேன்டீன் டீ நினைவு
இரவு முழுக்க சிரிப்பு மழை

[chorus]
பிரியா பிரியா இன்று உன் நாள்
பிரியா உன் சிரிப்பே எங்கள் ஒளி

[outro]
வாழ்க நீ பல்லாண்டு
"""

TANGLISH_OK = """[intro]

[verse]
kalloori canteen tea ninaivu
iravu muzhukka sirippu mazhai

[chorus]
Priya Priya indru un naal
Priya un sirippe engal oli

[outro]
vaazhga nee pallaandu
"""


FAKE_PROBE = {"python": "3.11.9", "torch": "2.7.1+cu128", "torch_cuda_build": "12.8", "cuda_ok": True,
              "gpu": "NVIDIA GeForce GTX 1650", "vram_gb": 4.29, "vram_free_gb": 2.9,
              "compute_capability": "7.5", "acestep_ok": True}


@pytest.fixture(autouse=True)
def _no_real_acestep_probe(monkeypatch):
    """Tests never start the real ACE-Step venv / touch the GPU."""
    from paattu import generate

    monkeypatch.setattr(generate, "probe_local", lambda timeout=180: dict(FAKE_PROBE))
