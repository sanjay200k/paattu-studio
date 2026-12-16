"""ffmpeg post-processing on generated sine audio (no GPU, no network)."""
import pytest

from paattu import audio, post, score
from paattu.preview import default_start, make_preview
from tests.conftest import needs_ffmpeg

pytestmark = needs_ffmpeg


def test_analyze_padded(padded_wav):
    m = audio.analyze(padded_wav)
    assert m.duration == pytest.approx(20.5, abs=0.05)
    assert m.lead_silence == pytest.approx(1.5, abs=0.1)
    assert m.tail_silence == pytest.approx(2.0, abs=0.1)
    assert m.max_inner_silence == pytest.approx(3.0, abs=0.1)
    assert m.clip_ratio == 0.0


def test_true_peak_and_lufs_of_sine(sine_wav):
    # -18 dBFS sine, -6 dB, -3 dB mono->stereo pan law
    assert audio.true_peak_db(sine_wav) == pytest.approx(-27.1, abs=0.5)
    assert -30 < audio.integrated_lufs(sine_wav) < -20


def test_clipping_detected(hot_wav):
    assert audio.clip_ratio(hot_wav) > 0.01
    m = audio.analyze(hot_wav)
    assert score.clipping_score(m.true_peak, m.clip_ratio) == 0.0


def test_master_hits_targets(padded_wav, tmp_path):
    tags = post.Tags(title="Test Song", artist="paattu-studio", comment="unit test")
    out = post.master(padded_wav, tmp_path / "final", tags)
    wav, mp3 = out["wav"], out["mp3"]
    m = audio.analyze(wav)
    assert m.lufs == pytest.approx(-14.0, abs=1.0)
    assert m.true_peak <= -1.0
    assert m.lead_silence < 0.2                       # leading silence trimmed
    assert m.duration == pytest.approx(17.0, abs=0.6)  # 20.5 - 1.5 lead - 2 tail
    info = audio.probe(wav)
    st = info["streams"][0]
    assert int(st["sample_rate"]) == 48000 and st["codec_name"] == "pcm_s24le"
    mp = audio.probe(mp3)
    assert mp["streams"][0]["codec_name"] == "mp3"
    assert 300_000 < int(mp["format"]["bit_rate"]) < 340_000
    assert mp["format"]["tags"]["title"] == "Test Song"


def test_master_quiet_input_is_raised(sine_wav, tmp_path):
    out = post.master(sine_wav, tmp_path / "f2")
    assert audio.integrated_lufs(out["wav"]) == pytest.approx(-14.0, abs=1.0)


def test_preview_length_bitrate_and_watermark(sine_wav, padded_wav, tmp_path):
    long = post.master(padded_wav, tmp_path / "m")["wav"]
    p = make_preview(long, tmp_path / "preview.mp3", length=12, start=0)
    info = audio.probe(p)
    assert float(info["format"]["duration"]) == pytest.approx(12.0, abs=0.15)
    assert 85_000 < int(info["format"]["bit_rate"]) < 110_000
    # watermark beeps at 0.5 s and 6.5 s: louder than the bare tone at those points
    assert audio.true_peak_db(p) > audio.true_peak_db(long) - 3


def test_preview_with_voice_tag(sine_wav, tmp_path):
    from tests.conftest import make_wav
    tag = make_wav(tmp_path / "tag.wav", "", ["sine=f=1500:d=0.5:sample_rate=48000"])
    p = make_preview(sine_wav, tmp_path / "pv.mp3", length=8, tag=tag)
    assert float(audio.probe(p)["format"]["duration"]) == pytest.approx(8.0, abs=0.15)


def test_default_start():
    assert default_start(30, 20) == 0.0
    assert default_start(180, 20) == 45.0
    assert default_start(180, 20, chorus_at=170) == 160.0


def test_rebalance(sine_wav, tmp_path):
    out = post.rebalance(sine_wav, sine_wav, tmp_path / "mix.wav", vocal_gain_db=-6)
    assert audio.duration(out) == pytest.approx(10.0, abs=0.05)
