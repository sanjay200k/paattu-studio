"""v0.2.1: beginner safety (typed Enter, Tamil name helper, run id, wrong paste), deliver, play summary,
report bpm, subtitle timing of unmatched opening lines."""
import json

import pytest
import typer
from typer.testing import CliRunner

from paattu import cli_pipeline as cp
from paattu import config, tamil
from paattu import video as V
from paattu.brief import Brief, load_brief
from paattu.cli import app, typed_enter
from paattu.deliver import LICENCE_LINE, build_delivery
from paattu.lyrics import LyricsBackendError, build_prompt, parse_response, pasted_junk
from paattu.report import write_report
from paattu.runs import create_run, short_ref

runner = CliRunner()
BASE = dict(recipient_name="Divya", occasion="30th birthday", relationship="sister",
            memories=["Madurai-la cycle ride", "first salary treat", "terrace-la late night pechu"],
            preset="birthday", language="tamil", length="short", vocal="female")
LYRICS = """[intro]
[verse]
சைக்கிள் ஓட்டின மதுரை தெரு
முதல் சம்பள ட்ரீட் நினைவு
[chorus]
திவ்யா ஹேப்பி பர்த்டே திவ்யா
சிரிச்சுக்கிட்டே வாழு திவ்யா
[outro]
எங்க வீட்டு சந்தோஷம் நீ
"""


@pytest.fixture
def runs_root(tmp_path, monkeypatch):
    root = tmp_path / "runs"
    root.mkdir()
    monkeypatch.setattr(config, "RUNS_DIR", root)
    return root


def new_run(root, **kw):
    return create_run(Brief(**{**BASE, **kw}), root=root)


# ----------------------------------------------------------------------------- 7. typed "Enter"
@pytest.mark.parametrize("text", ["Enter", "enter", "Enter (happy)", "ENTER key", " [Enter]", "<enter>"])
def test_typed_enter_detected(text):
    assert typed_enter(text)


@pytest.mark.parametrize("text", ["", "happy", "entertaining", "Entertainer song", "re-enter"])
def test_real_answers_not_mistaken_for_enter(text):
    assert not typed_enter(text)


def _brief_answers(mood_answers, tamil_answers=("", "")):
    """new-brief answers for a birthday song; tamil_answers = (Tamil name prompt, guess prompt)."""
    return ["birthday", "Divya", *tamil_answers, "", "", "sister", "m1", "m2", "m3", *mood_answers,
            "tamil", "female", "short", ""]


def test_new_brief_refuses_typed_enter_and_keeps_default(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRIEFS_DIR", tmp_path)
    r = runner.invoke(app, ["new-brief"], input="\n".join(_brief_answers(["Enter (happy)", ""])) + "\n")
    assert r.exit_code == 0, r.output
    assert "Press the Enter key, don't type it" in r.output
    b = load_brief(next(tmp_path.glob("*.yaml")))
    assert b.mood == "happy" and b.relationship == "sister"


def test_new_brief_tamil_name_guess_accepted(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRIEFS_DIR", tmp_path)
    r = runner.invoke(app, ["new-brief"], input="\n".join(_brief_answers([""])) + "\n")
    assert r.exit_code == 0, r.output
    assert "திவ்யா" in r.output
    assert load_brief(next(tmp_path.glob("*.yaml"))).tamil_name == "திவ்யா"


@pytest.mark.parametrize("answer,expected", [("2", "திவ்ய"), ("n", ""), ("திவியா", "திவியா")])
def test_new_brief_tamil_name_other_choices(tmp_path, monkeypatch, answer, expected):
    monkeypatch.setattr(config, "BRIEFS_DIR", tmp_path)
    r = runner.invoke(app, ["new-brief"], input="\n".join(_brief_answers([""], ("", answer))) + "\n")
    assert r.exit_code == 0, r.output
    assert load_brief(next(tmp_path.glob("*.yaml"))).tamil_name == expected


def test_new_brief_typed_tamil_name_skips_guesses(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRIEFS_DIR", tmp_path)
    answers = ["birthday", "Divya", "திவ்யா", "", "", "sister", "m1", "m2", "m3", "", "tamil", "female", "short", ""]
    r = runner.invoke(app, ["new-brief"], input="\n".join(answers) + "\n")
    assert r.exit_code == 0, r.output
    assert "Guesses" not in r.output
    assert load_brief(next(tmp_path.glob("*.yaml"))).tamil_name == "திவ்யா"


@pytest.mark.parametrize("latin,ta", [("Divya", "திவ்யா"), ("Deepa", "தீபா")])
def test_initial_d_guess_is_tha(latin, ta):
    assert tamil.transliterate_name(latin)[0] == ta


# ----------------------------------------------------------------------------- 9. big run id
def test_big_text_draws_digits():
    art = cp.big_text("115951")
    assert len(art.splitlines()) == 5 and "█" in art
    assert cp.big_text("birthday-divya") == "birthday-divya"


# ----------------------------------------------------------------------------- 10. wrong paste
def test_pasted_prompt_is_refused():
    prompt = build_prompt(Brief(**BASE))
    assert "prompt" in pasted_junk(prompt)
    with pytest.raises(LyricsBackendError, match="ONLY"):
        parse_response(prompt)


@pytest.mark.parametrize("text", [
    "PS F:\\AI automation\\paattu-studio\\Main_content> python -m paattu make briefs\\x.yaml\n[verse]\nவரி",
    "F:\\AI automation>python something\n",
    "Traceback (most recent call last):\n  File x\n",
    "RULES\n1. Simple Tamil\n",
])
def test_terminal_text_is_refused(text):
    assert pasted_junk(text)


def test_real_lyrics_are_not_junk():
    assert pasted_junk(LYRICS) == ""
    assert parse_response(LYRICS)["tamil"].strip()
    assert pasted_junk('{"tamil": "[verse]\\nவரி", "tanglish": ""}') == ""


def test_wait_for_paste_refuses_junk_then_accepts(tmp_path, monkeypatch, capsys):
    prompt, resp = tmp_path / "prompt.txt", tmp_path / "response.txt"
    prompt.write_text("x", encoding="utf-8")
    resp.write_text("# comment\n", encoding="utf-8")
    pastes = iter(["# c\nYou are a Tamil lyricist writing...\n", "# c\n" + LYRICS])
    opened = []
    monkeypatch.setattr(cp, "_open_in_editor", lambda p: opened.append(p))

    def fake_prompt(*a, **k):
        resp.write_text(next(pastes), encoding="utf-8")
        return ""
    monkeypatch.setattr(typer, "prompt", fake_prompt)
    cp._wait_for_paste(prompt, resp, open_editor=False)
    out = capsys.readouterr().out
    assert "Not accepted" in out and "THIS RUN" in out
    assert opened == []  # --no-open


def test_wait_for_paste_opens_this_runs_files(tmp_path, monkeypatch):
    prompt, resp = tmp_path / "prompt.txt", tmp_path / "response.txt"
    prompt.write_text("x", encoding="utf-8")
    resp.write_text("# comment\n", encoding="utf-8")
    opened = []
    monkeypatch.setattr(cp, "_open_in_editor", lambda p: opened.append(p))

    def fake_prompt(*a, **k):
        resp.write_text(LYRICS, encoding="utf-8")
        return ""
    monkeypatch.setattr(typer, "prompt", fake_prompt)
    cp._wait_for_paste(prompt, resp)
    assert opened == [prompt, resp]


def test_make_and_resume_have_open_flag():
    for cmd in ("make", "resume", "lyrics"):
        out = runner.invoke(app, [cmd, "--help"], env={"COLUMNS": "200"}).output
        assert "--no-open" in out, cmd


# ----------------------------------------------------------------------------- 11. deliver
def _picked_run(root, **kw):
    run = new_run(root, **kw)
    run.lyrics_ta.write_text(LYRICS, encoding="utf-8")
    run.final_dir.mkdir()
    for f in ("final.mp3", "preview.mp3", "video_9x16.mp4", "video_16x9.mp4"):
        (run.final_dir / f).write_bytes(b"x")
    return run


def test_deliver_builds_folder_and_messages(runs_root):
    run = _picked_run(runs_root)
    d = build_delivery(run)
    names = {p.name for p in d.folder.iterdir()}
    assert {"final.mp3", "video_9x16.mp4", "video_16x9.mp4", "lyrics.ta.txt", "preview.mp3",
            "whatsapp_message.txt", "preview_message.txt"} <= names
    assert not d.missing
    msg = (d.folder / "whatsapp_message.txt").read_text(encoding="utf-8")
    assert LICENCE_LINE in msg and "for personal use and your own channel / social media" in msg
    assert "Divya" in msg and "final.mp3" in msg and "video_9x16.mp4" in msg
    prev = (d.folder / "preview_message.txt").read_text(encoding="utf-8")
    assert "preview" in prev.lower() and "payment" in prev.lower() and "final.mp3" not in prev


def test_deliver_reports_missing_video(runs_root):
    run = _picked_run(runs_root)
    (run.final_dir / "video_16x9.mp4").unlink()
    d = build_delivery(run)
    assert d.missing == ["video_16x9.mp4"]
    assert "video_16x9" not in (d.folder / "whatsapp_message.txt").read_text(encoding="utf-8")


def test_deliver_needs_pick(runs_root):
    run = new_run(runs_root)
    with pytest.raises(FileNotFoundError, match="pick"):
        build_delivery(run)
    r = runner.invoke(app, ["deliver", short_ref(run)])
    assert r.exit_code == 1 and "pick" in r.output


def test_deliver_cli_prints_folder(runs_root):
    run = _picked_run(runs_root)
    r = runner.invoke(app, ["deliver", short_ref(run)], env={"COLUMNS": "300"})
    assert r.exit_code == 0, r.output
    assert "Deliver folder" in r.output and "deliver" in r.output and "preview_message.txt" in r.output


# ----------------------------------------------------------------------------- 12. play summary
def test_play_summary_lists_files_and_deliver(runs_root, capsys, monkeypatch):
    monkeypatch.setattr(cp.console, "width", 300)
    run = _picked_run(runs_root)
    cp.print_play_summary(run)
    out = capsys.readouterr().out
    for f in ("final.mp3", "preview.mp3", "video_9x16.mp4"):
        assert f in out
    assert f"python -m paattu deliver {short_ref(run)}" in out
    assert "No ratings yet" in out


# ----------------------------------------------------------------------------- report bpm
def test_report_shows_generated_bpm_with_clarity(runs_root):
    run = new_run(runs_root)
    run.write_json(run.job_file, {"bpm": 99, "clarity": True, "takes": []})
    text = write_report(run, [])
    assert "bpm: 99 (clarity, from 110)" in text
    run.write_json(run.job_file, {"bpm": 96, "clarity": False, "takes": []})
    assert "bpm: 96" in write_report(run, [])


# ----------------------------------------------------------------------------- subtitle timing
def test_unmatched_opening_lines_sit_before_first_match_not_in_intro():
    # real case (run 115951): whisper missed the first verse lines, the 4th line matched at 26.5 s
    spans = [None, None, None, (26.5, 30.7, True), (31.6, 35.0, True), (37.2, 40.0, True), (40.6, 44.8, True)]
    out = V._fill_gaps(spans, total=57.3)
    assert out[0][0] > 8.0                      # not at 0.5 s, during the intro
    assert out[2][1] <= 26.5 and not out[0][2]  # still ends before the matched line
    starts = [s for s, _, _ in out]
    assert starts == sorted(starts)


def test_unmatched_middle_gap_unchanged():
    spans = V._fill_gaps([(1.0, 2.0, True), None, (6.0, 7.0, True)], total=10)
    assert spans[1][0] == pytest.approx(2.0)


def test_typical_line_fallback():
    assert V._typical_line([None, None]) == 4.0
    assert V._typical_line([(0, 1, True), (5, 6, True), (10, 11, True)]) == 5.0
