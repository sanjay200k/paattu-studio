"""Milestone 3: Tamil quality (defaults, short-song rules, bpm/clarity, lenient recall, listen, chorus preview)."""
import json
from pathlib import Path

import yaml
from typer.testing import CliRunner

from paattu import cli_pipeline as cp
from paattu import config, score, tamil
from paattu import generate as G
from paattu import listen as lis
from paattu.brief import Brief
from paattu.cli import app
from paattu.lyrics import build_prompt
from paattu.lyrics_qa import run_qa
from paattu.report import report_result, write_report
from paattu.video import TimedLine, build_timed_lines, first_chorus_start
from tests.test_fixes import RUN_TA
from tests.test_m1_fixes import BASE, REAL_TRANSCRIPT, FakeBackend, new_run, runs_root, words_from  # noqa: F401

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[1]


# ----------------------------------------------------------------------------- 17. Tamil default
def test_default_language_is_tamil():
    b = Brief(**{k: v for k, v in BASE.items() if k != "language"})
    assert b.language == "tamil"
    assert Brief(**{**BASE, "language": "both"}).language == "both"  # still allowed


def test_example_vocal_briefs_are_tamil():
    for f in (ROOT / "briefs").glob("example_*.yaml"):
        data = yaml.safe_load(f.read_text(encoding="utf-8"))
        if "instrumental" not in f.name:
            assert data["language"] == "tamil", f.name


# ----------------------------------------------------------------------------- 18. short-song prompt + QA
def test_short_prompt_has_singable_rules():
    p = build_prompt(Brief(**{**BASE, "length": "short"}))
    assert "SHORT SONG" in p and "6 to 9 syllables" in p and "1 [verse], 1 [chorus], 1 short [outro]" in p
    assert "Tamil letters" in p and 'name "Priya" at the START or the END' in p
    assert "[verse]  (4 lines)" in p and "[chorus]  (4 lines)" in p and "[outro]  (2 lines)" in p
    assert "6-9 syllables" in p


def test_full_prompt_has_no_short_block():
    p = build_prompt(Brief(**{**BASE, "length": "full"}))
    assert "SHORT SONG" not in p and "6-9 syllables" in p


SHORT_TOO_LONG = """[verse]
காலை சூரியன் உனக்காக உதிச்சு
[chorus]
ஹேப்பி பர்த்டே பிரியா பிரியா
நூறாண்டு வாழ்க நீ பிரியா
[verse]
அன்பும் மகிழ்ச்சியும் உனக்காக எப்போதும் இருக்கட்டும் இன்று
[chorus]
ஹேப்பி பர்த்டே பிரியா பிரியா
நூறாண்டு வாழ்க நீ பிரியா
"""


def test_qa_warns_too_many_sections_and_long_lines():
    r = run_qa(SHORT_TOO_LONG, "", name="Priya", tamil_name="பிரியா", language="tamil", length="short")
    w = "\n".join(r.warnings)
    assert "too many sections for a short song (4 lyric sections" in w
    assert "over 10 syllables" in w and "அன்பும் மகிழ்ச்சியும்" in w
    assert r.ok  # warnings only


def test_qa_short_song_with_three_sections_is_quiet():
    r = run_qa(RUN_TA, "", name="Priya", tamil_name="பிரியா", language="tamil", length="short")
    assert not any("too many sections" in w for w in r.warnings)
    # the full-length check does not apply to full songs
    r2 = run_qa(SHORT_TOO_LONG, "", name="Priya", tamil_name="பிரியா", language="tamil", length="full")
    assert not any("too many sections" in w for w in r2.warnings)


# ----------------------------------------------------------------------------- 19. --bpm / --clarity
class _Run:
    name = "x"


def test_build_job_bpm_override_and_clarity():
    b = Brief(**BASE)  # birthday preset: 110 bpm
    j = G.build_job(_Run(), b, 1, 1, "local", "[chorus]\nபிரியா", "")
    assert j["bpm"] == 110 and j["bpm_source"] == "preset" and j["clarity"] is False
    j = G.build_job(_Run(), b, 1, 1, "local", "[chorus]\nபிரியா", "", bpm=96)
    assert j["bpm"] == 96 and j["bpm_source"] == "flag"
    j = G.build_job(_Run(), b, 1, 1, "local", "[chorus]\nபிரியா", "", clarity=True)
    assert j["bpm"] == 99 and j["clarity"] is True and G.CLARITY_TAGS in j["caption"]
    j = G.build_job(_Run(), b, 1, 1, "local", "[chorus]\nபிரியா", "", bpm=100, clarity=True)
    assert j["bpm"] == 90
    inst = Brief(preset="reel_background", title="t")
    j = G.build_job(_Run(), inst, 1, 1, "local", clarity=True)
    assert j["clarity"] is False and j["bpm"] == 100 and G.CLARITY_TAGS not in j["caption"]


def test_generate_cli_passes_bpm_and_clarity(runs_root, monkeypatch):
    run = new_run(runs_root)
    run.lyrics_ta.write_text("[verse]\nகாலை\n[chorus]\nபிரியா பிரியா\n", encoding="utf-8")
    fb = FakeBackend()
    monkeypatch.setattr(G, "get_backend", lambda name="auto": fb)
    r = runner.invoke(app, ["generate", run.name, "--takes", "1", "--override-qa", "--bpm", "120", "--clarity"],
                      env={"COLUMNS": "250"})
    assert r.exit_code == 0, r.output
    assert fb.jobs[-1]["bpm"] == 108 and fb.jobs[-1]["clarity"] is True
    assert "Clarity mode: 120 -> 108 bpm" in r.output
    assert json.loads(run.job_file.read_text(encoding="utf-8"))["bpm_source"] == "flag"


def test_make_and_resume_have_bpm_and_clarity():
    for cmd in ("make", "resume", "generate"):
        out = runner.invoke(app, [cmd, "--help"], env={"COLUMNS": "200"}).output
        assert "--bpm" in out and "--clarity" in out, cmd


# ----------------------------------------------------------------------------- 20. lenient matching
def test_lenient_map_folds_sound_alikes():
    assert tamil.lenient("ள ழ ல") == "ல ல ல"
    assert tamil.lenient("ண ந ன") == "ன ன ன"
    assert tamil.lenient("ற") == "ர"
    assert tamil.lenient("ஆ ஈ ஊ ஏ ஓ") == "அ இ உ எ ஒ"
    assert tamil.lenient("கா கீ கூ கே கோ") == "க கி கு கெ கொ"
    assert tamil.lenient("கண்ணே") == tamil.lenient("கன்னெ")


def test_lenient_recall_on_docs06_transcript():
    strict = score.word_recall(RUN_TA, REAL_TRANSCRIPT)
    lenient = score.word_recall(RUN_TA, REAL_TRANSCRIPT, lenient=True)
    assert 0 < strict <= lenient <= 1
    # the docs/06 pairs: sung vs heard
    assert score.word_recall("[verse]\nகாலை சூரியன் உதிச்சு", "காலை சூர்யின் உதிக்ச்சு", lenient=True) == 1.0
    # real misses stay misses: பெயர் was not sung at all (whisper heard ரூந்தையில்)
    assert score.word_recall("[verse]\nபெயர்", "ரூந்தையில்", lenient=True) == 0.0


def test_lenient_beats_strict_on_swapped_letters():
    lyr, heard = "[chorus]\nகண்ணே பழம் வாழ்க", "கன்னெ பலம் வால்க"
    assert score.word_recall(lyr, heard) < 1.0
    assert score.word_recall(lyr, heard, lenient=True) == 1.0


def test_score_rows_have_strict_and_lenient(tmp_path):
    from paattu.audio import AudioMetrics

    m = AudioMetrics(duration=60.0, lufs=-14.0, true_peak=-1.5, clip_ratio=0.0, max_inner_silence=0.0,
                     lead_silence=0.0, tail_silence=0.0)
    s = score.score_audio(tmp_path / "take_01.wav", 60, False, "[chorus]\nகண்ணே பழம் வாழ்க",
                          "கன்னெ பலம் வால்க", ["பிரியா"], metrics=m)
    row = s.row()
    assert row["recall"] < row["recall_lenient"] == 1.0
    assert s.sub["recall"] == row["recall_lenient"]  # ranking uses lenient


def test_bar_uses_strict_and_notes_lenient(runs_root):
    run = new_run(runs_root)
    rows = [{"take": "take_01", "total": 80.0, "recall": 0.6, "recall_lenient": 0.75, "name_heard": True,
             "max_inner_silence": 0.0}]
    run.scores_json.write_text(json.dumps(rows), encoding="utf-8")
    text = write_report(run, rows)
    v = run.flag("verdict")
    assert v["pass"] is False and v["lenient_would_pass"] is True
    assert v["recall_strict"] == 0.6 and v["recall_lenient"] == 0.75
    assert "Would pass with lenient matching (75% lenient vs 60% strict)" in text
    assert "recall strict" in text and "recall lenient" in text
    assert report_result(run) == "FAIL (lenient: pass) (pre-master)"


# ----------------------------------------------------------------------------- 21. listen + ratings
def test_rank_rows_rated_first():
    rows = [{"take": "take_01", "total": 90.0}, {"take": "take_02", "total": 70.0},
            {"take": "take_03", "total": 60.0}, {"take": "take_04", "total": 80.0}]
    ratings = {"take_03": {"clarity": 5, "overall": 4}, "take_02": {"clarity": 4, "overall": 5},
               "take_04": {"clarity": None, "overall": None}}
    out = score.rank_rows(rows, ratings)
    # 02 and 03 both 4.5 -> auto score breaks the tie; then unrated by auto score
    assert [r["take"] for r in out] == ["take_02", "take_03", "take_01", "take_04"]
    assert out[0]["rating"] == 4.5 and out[2]["rating"] is None
    assert score.rating_value({"clarity": 3}) == 3.0 and score.rating_value({}) is None


def test_parse_rating():
    assert lis.parse_rating("") is None and lis.parse_rating(" 4 ") == 4
    for bad in ("0", "6", "x", "3.5"):
        try:
            lis.parse_rating(bad)
            raise AssertionError(bad)
        except ValueError:
            pass


def test_listen_stores_ratings_and_reranks(runs_root, monkeypatch):
    run = new_run(runs_root)
    run.takes_dir.mkdir()
    for i in (1, 2, 3):
        (run.takes_dir / f"take_{i:02d}.wav").write_bytes(b"x")
    rows = [{"take": f"take_{i:02d}", "total": t, "recall": 0.8, "recall_lenient": 0.8, "name_heard": True,
             "max_inner_silence": 0.0, "lufs": -14.0, "true_peak": -1.0, "duration": 60.0}
            for i, t in ((1, 90.0), (2, 80.0), (3, 70.0))]
    run.scores_json.write_text(json.dumps(rows), encoding="utf-8")
    played = []
    monkeypatch.setattr(lis, "play", lambda p: played.append(p.name))
    answers = iter(["2", "", "", "", "5", "5"])  # take_01: clarity 2; take_02: skipped; take_03: 5/5
    monkeypatch.setattr(lis, "ask_rating", lambda label: (lambda a: None if a == "" else int(a))(next(answers)))
    r = runner.invoke(app, ["listen", run.name], env={"COLUMNS": "250"})
    assert r.exit_code == 0, r.output
    assert played == ["take_01.wav", "take_02.wav", "take_03.wav"]
    ratings = run.flag("ratings")
    assert set(ratings) == {"take_01", "take_03"} and ratings["take_03"]["overall"] == 5
    assert "pick" in r.output and " 3" in r.output.split("Next:")[-1]  # take_03 now ranks first
    assert "| take_03 | 5 (c5/o5) |" in run.report_file.read_text(encoding="utf-8")
    assert run.flag("verdict")["take"] == "take_03"


def test_listen_cli_reasks_invalid_rating(monkeypatch):
    prompts = iter(["9", "abc", "3"])
    monkeypatch.setattr("typer.prompt", lambda *a, **k: next(prompts))
    assert lis.ask_rating("clarity") == 3


# ----------------------------------------------------------------------------- 22. preview at first chorus
def test_first_chorus_start_from_matched_line():
    words = words_from("காலை சூரியன் உனக்காக உதிச்சு ஹேப்பி பர்த்டே பிரியா பிரியா", step=1.0, start=5.0)
    text = "[intro]\n[verse]\nகாலை சூரியன் உனக்காக உதிச்சு\n[chorus]\nஹேப்பி பர்த்டே பிரியா பிரியா\n"
    lines = build_timed_lines(text, "", words, 30.0)
    t = first_chorus_start(text, lines)
    assert t is not None and 8.5 <= t <= 9.0  # chorus words start at 9.0 s, shown 0.15 s early


def test_first_chorus_start_none_when_unmatched():
    lines = [TimedLine("a", "", 1.0, 2.0, False), TimedLine("b", "", 2.0, 3.0, False)]
    assert first_chorus_start("[verse]\na\n[chorus]\nb\n", lines) is None
    assert first_chorus_start("[verse]\na\nb\n", lines) is None


def test_preview_falls_back_to_25_percent():
    from paattu.preview import default_start

    assert default_start(100.0, 20.0, None) == 25.0
    assert default_start(100.0, 20.0, 42.0) == 42.0
    assert default_start(100.0, 20.0, 95.0) == 80.0
