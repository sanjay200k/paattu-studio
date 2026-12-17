import pytest

from paattu import video as V
from paattu.report import quality_bar, verdict


def test_ass_time():
    assert V.ass_time(0) == "0:00:00.00"
    assert V.ass_time(3723.456) == "1:02:03.46"


def test_align_lines_monotonic():
    lines = ["ஒன்று இரண்டு", "மூன்று நான்கு"]
    words = [{"word": w, "start": s, "end": s + 0.5} for w, s in
             [("ஒன்று", 1.0), ("இரண்டு", 1.6), ("noise", 3.0), ("மூன்று", 5.0), ("நான்கு", 5.6)]]
    spans = V.align_lines(lines, words, total=10)
    assert spans[0][:2] == (1.0, 2.1) and spans[0][2]
    assert spans[1][0] == 5.0 and spans[1][2]


def test_unmatched_lines_spread_evenly():
    spans = V.align_lines(["a b", "c d", "e f"], [], total=30)
    starts = [s for s, _, _ in spans]
    assert starts == sorted(starts) and not any(m for *_, m in spans)
    assert spans[-1][1] <= 30


def test_gap_is_interpolated():
    spans = V._fill_gaps([(1.0, 2.0, True), None, (6.0, 7.0, True)], total=10)
    assert spans[1][0] == pytest.approx(2.0) and not spans[1][2]


def test_build_ass_has_styles_and_events():
    lines = [V.TimedLine("பிரியா {x}", "Priya", 1.0, 3.0, True)]
    ass = V.build_ass(lines, (1080, 1920), title="Title", total=10)
    assert "PlayResX: 1080" in ass and "Noto Sans Tamil" in ass
    assert ass.count("Dialogue:") == 3            # title + main + sub
    assert "{x}" not in ass                        # braces escaped


def test_quality_bar_master():
    good = {"recall": 0.8, "name_heard": True, "true_peak": -1.6, "clip_ratio": 0.0, "lufs": -14.2,
            "max_inner_silence": 0.5}
    assert verdict(quality_bar(good, instrumental=False, mastered=True))
    for bad in ({"recall": 0.5}, {"name_heard": False}, {"true_peak": -0.2}, {"lufs": -16.0},
                {"max_inner_silence": 2.5}):
        assert not verdict(quality_bar({**good, **bad}, instrumental=False, mastered=True)), bad


def test_quality_bar_instrumental_skips_speech():
    row = {"true_peak": -1.6, "clip_ratio": 0.0, "lufs": -14.0, "max_inner_silence": 0.0}
    checks = quality_bar(row, instrumental=True, mastered=True)
    assert all("lyric" not in c[0] and "name" not in c[0] for c in checks)
    assert verdict(checks)


def test_pre_master_ignores_loudness():
    row = {"recall": 0.9, "name_heard": True, "true_peak": -30, "lufs": -35, "max_inner_silence": 0}
    assert verdict(quality_bar(row, instrumental=False, mastered=False))
