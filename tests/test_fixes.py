"""Tests for the fixes from the first real run (runs/20261216-123731_birthday-priya)."""
import json
import re
from types import SimpleNamespace

import pytest
import typer
from typer.testing import CliRunner

from paattu import cli_pipeline as cp
from paattu import config, tamil
from paattu.brief import Brief, load_brief
from paattu.cli import app
from paattu.generate import build_job, ensure_structure_intro
from paattu.lyrics import RESPONSE_TEMPLATE, has_content, model_lyrics, parse_response
from paattu.lyrics_qa import run_qa
from paattu.report import write_report
from paattu.runs import create_run

runner = CliRunner()
BASE = dict(recipient_name="Priya", occasion="25th birthday", relationship="best friend",
            memories=["a", "b", "c"], preset="birthday", language="both", length="short", vocal="female")
STRUCT = ["intro", "verse", "chorus", "outro"]
TAMIL_RE = re.compile("[஀-௿]")

# exact lyrics from the failing run
RUN_TA = """[verse]
காலை சூரியன் உனக்காக உதிச்சு
காற்றும் இன்று உன் பெயர் சொல்லுது
சிரிப்பால நீ வீடு நிரப்புவ
உன் நாள் இன்று, கொண்டாடுவோம் வா
[chorus]
ஹேப்பி பர்த்டே பிரியா, பிரியா
நூறாண்டு வாழ்க நீ பிரியா
அன்பும் மகிழ்ச்சியும் உனக்காக
இந்த பாட்டு உனக்கு மட்டும் தான்
[outro]
பிரியா... வாழ்க வாழ்க
இந்த நாள் போல் என்னாளும் சந்தோஷம்
"""
RUN_TL = """[verse]
Kaalai sooriyan unakkaaga udhichchu
Kaatrum indru un peyar solludhu
Sirippaala nee veedu nirappuva
Un naal indru, kondaaduvom vaa
[chorus]
Happy birthday Priya, Priya
Nooraandu vaazhga nee Priya
Anbum magizhchiyum unakkaaga
Indha paattu unakku mattum dhaan
[outro]
Priya... vaazhga vaazhga
Indha naal pol ennaalum santhosham
"""


@pytest.fixture
def runs_root(tmp_path, monkeypatch):
    root = tmp_path / "runs"
    root.mkdir()
    monkeypatch.setattr(config, "RUNS_DIR", root)
    return root


def make_run(root, ta=RUN_TA, tl=RUN_TL, **brief_kw):
    run = create_run(Brief(**{**BASE, **brief_kw}), root=root)
    if ta:
        run.lyrics_ta.write_text(ta, encoding="utf-8")
    if tl:
        run.lyrics_tanglish.write_text(tl, encoding="utf-8")
    return run


# ----------------------------------------------------------------------------- 1. tamil name
def test_brief_tamil_name_optional():
    assert Brief(**BASE).tamil_name == ""
    assert Brief(**BASE, tamil_name="  பிரியா ").tamil_name == "பிரியா"


@pytest.mark.parametrize("name", ["example_birthday", "example_love", "example_creator_intro", "example_instrumental"])
def test_example_briefs_load_and_have_tamil_name(name):
    b = load_brief(config.BRIEFS_DIR / f"{name}.yaml")
    assert bool(b.tamil_name) == (not b.instrumental)


def test_run_lyrics_pass_with_tamil_name():
    r = run_qa(RUN_TA, RUN_TL, name="Priya", tamil_name="பிரியா", expected_structure=STRUCT)
    assert r.ok, r.errors


def test_run_lyrics_pass_without_tamil_name_via_transliteration():
    """The original bug: no name_tamil anywhere -> must not be a blocking error."""
    r = run_qa(RUN_TA, RUN_TL, name="Priya", expected_structure=STRUCT)
    assert r.ok, r.errors


def test_name_with_ellipsis_and_punctuation_counts():
    ta = "[chorus]\nபிரியா... வாழ்க\nவா, பிரியா!\n"
    r = run_qa(ta, "", name="Priya", tamil_name="பிரியா", language="tamil")
    assert not any("mentions" in e for e in r.errors)


def test_explicit_tamil_name_missing_is_error():
    ta = RUN_TA.replace("பிரியா", "ரியா")
    r = run_qa(ta, RUN_TL, name="Priya", tamil_name="பிரியா")
    assert any("tamil: [chorus]" in e and "பிரியா" in e for e in r.errors)


def test_unknown_name_without_tamil_name_is_warning_only():
    ta = RUN_TA.replace("பிரியா", "ஜானு")
    r = run_qa(ta, RUN_TL, name="Priya")
    assert not any(e.startswith("tamil: [chorus]") for e in r.errors)
    assert any("tamil_name" in w for w in r.warnings)


def test_latin_name_still_required_in_tanglish():
    r = run_qa(RUN_TA, RUN_TL.replace("Priya", "Jaanu"), name="Priya", tamil_name="பிரியா")
    assert any(e.startswith("tanglish: [chorus]") for e in r.errors)


@pytest.mark.parametrize("latin,ta", [("Priya", "பிரியா"), ("Meena", "மீனா"), ("Arun", "அருண்"), ("Karthik", "கார்த்திக்")])
def test_transliterate_name(latin, ta):
    assert ta in tamil.transliterate_name(latin)


def test_transliterate_empty():
    assert tamil.transliterate_name("") == []


# ----------------------------------------------------------------------------- 3. manual input
def test_parse_json_still_works():
    d = parse_response(json.dumps({"tamil": "[chorus]\nபிரியா", "tanglish": "[chorus]\nPriya"}))
    assert d["tamil"].endswith("பிரியா") and d["tanglish"].endswith("Priya")


def test_parse_tanglish_separator_block():
    d = parse_response(RUN_TA + "\n=== TANGLISH ===\n" + RUN_TL)
    assert d["tamil"].strip() == RUN_TA.strip() and d["tanglish"].strip() == RUN_TL.strip()


def test_parse_separator_case_and_tamil_header():
    d = parse_response("=== TAMIL ===\n" + RUN_TA + "\n=== tanglish ===\n" + RUN_TL)
    assert d["tamil"].startswith("[verse]") and d["tanglish"].startswith("[verse]")


def test_parse_only_tamil():
    d = parse_response(RUN_TA)
    assert d["tamil"].strip() == RUN_TA.strip() and d["tanglish"] == ""


def test_parse_only_tanglish():
    d = parse_response(RUN_TL)
    assert d["tanglish"].strip() == RUN_TL.strip() and d["tamil"] == ""


def test_comment_lines_ignored_and_template_is_empty():
    assert not has_content(RESPONSE_TEMPLATE)
    d = parse_response(RESPONSE_TEMPLATE + "\n" + RUN_TA + "=== TANGLISH ===\n" + RUN_TL)
    assert "#" not in d["tamil"] and "#" not in d["tanglish"]
    assert d["tamil"].startswith("[verse]")


def test_only_one_script_qa_and_generation():
    r = run_qa(RUN_TA, "", name="Priya", tamil_name="பிரியா", language="both")
    assert r.ok, r.errors
    assert any("tanglish: empty" in w for w in r.warnings)
    b = Brief(**BASE)
    assert model_lyrics(b, RUN_TA, "", 1) == (RUN_TA, "tamil")
    assert model_lyrics(b, "", RUN_TL, 0) == (RUN_TL, "tanglish")


def test_manual_backend_writes_template_and_reads_direct_edits(tmp_path):
    from paattu.lyrics import generate_lyrics

    def paste(prompt_path, response_path):
        assert response_path.read_text(encoding="utf-8").startswith("#")  # example template at the top
        (tmp_path / "lyrics.ta.txt").write_text(RUN_TA, encoding="utf-8")  # user edits lyrics file directly

    lyr = generate_lyrics(Brief(**BASE), tmp_path, backend="manual", wait_for_paste=paste)
    assert "பிரியா" in lyr.tamil and lyr.tanglish == ""


# ----------------------------------------------------------------------------- 2. approve override
def _answers(monkeypatch, *answers):
    it = iter(answers)
    monkeypatch.setattr(typer, "prompt", lambda *a, **k: next(it))


def test_yes_anyway_overrides_and_logs_in_report(runs_root, monkeypatch):
    run = make_run(runs_root, tamil_name="ஜானு")  # explicit tamil name not in lyrics -> QA error
    _answers(monkeypatch, "y")
    cp.approve_lyrics(run, run.brief(), ask=True)
    assert run.flag("qa_override") is True
    assert "approved" in run.completed_stages()
    text = write_report(run, [])
    assert "QA overridden by user" in text


def test_recheck_after_edit_then_approve(runs_root, monkeypatch):
    run = make_run(runs_root, tamil_name="ஜானு")
    prompts = []

    def fake(msg, *a, **k):
        prompts.append(msg)
        if len(prompts) == 1:
            run.lyrics_ta.write_text(RUN_TA.replace("பிரியா", "ஜானு"), encoding="utf-8")
            return "r"
        return "y"

    monkeypatch.setattr(typer, "prompt", fake)
    cp.approve_lyrics(run, run.brief(), ask=True)
    assert "es-anyway" in prompts[0] and "es-anyway" not in prompts[1]
    assert run.flag("qa_override") is False


def test_quit_exits_with_resume_hint(runs_root, monkeypatch, capsys):
    run = make_run(runs_root)
    _answers(monkeypatch, "q")
    with pytest.raises(typer.Exit):
        cp.approve_lyrics(run, run.brief(), ask=True)
    assert "resume" in capsys.readouterr().out


def test_generate_with_qa_errors_offers_override(runs_root, monkeypatch):
    run = make_run(runs_root, tamil_name="ஜானு")
    _answers(monkeypatch, "y")
    cp.approve_lyrics(run, run.brief(), ask=False)  # what `generate` does: no hard stop
    assert run.flag("qa_override") is True


def test_noninteractive_errors_stop_unless_override(runs_root):
    run = make_run(runs_root, tamil_name="ஜானு")
    with pytest.raises(typer.Exit):
        cp.approve_lyrics(run, run.brief(), ask=False, interactive=False)
    cp.approve_lyrics(run, run.brief(), ask=False, interactive=False, override_qa=True)
    assert run.flag("qa_override") is True


# ----------------------------------------------------------------------------- 4. resume
def test_stage_inference_from_files(runs_root):
    run = make_run(runs_root)
    assert run.completed_stages() == ["lyrics"] and run.next_stage() == "approved"
    run.takes_dir.mkdir()
    (run.takes_dir / "take_01.wav").write_bytes(b"")
    run.scores_json.write_text("[]", encoding="utf-8")
    assert run.completed_stages() == ["lyrics", "generate", "score"]
    run.mark_stage("approved")
    assert run.last_stage() == "score" and run.next_stage() == "pick"
    assert "approved" in json.loads(run.run_json.read_text(encoding="utf-8"))["stages"]


def _stub_pipeline(monkeypatch, calls):
    def gen(run_ref, *a, **k):
        calls.append("generate")
        r = cp.open_run(run_ref)
        r.takes_dir.mkdir(exist_ok=True)
        (r.takes_dir / "take_01.wav").write_bytes(b"")
        r.mark_stage("generate")
        return r

    def score(run_ref):
        calls.append("score")
        r = cp.open_run(run_ref)
        rows = [{"take": "take_01", "total": 50.0}]
        r.scores_json.write_text(json.dumps(rows), encoding="utf-8")
        return r, rows

    def pick(run_ref, take_n, *a, **k):
        calls.append(f"pick{take_n}")
        return cp.open_run(run_ref)

    monkeypatch.setattr(cp, "do_generate", gen)
    monkeypatch.setattr(cp, "do_score", score)
    monkeypatch.setattr(cp, "do_pick", pick)
    monkeypatch.setattr(cp, "print_scores", lambda *a, **k: None)


def test_resume_runs_missing_stages_in_order(runs_root, monkeypatch):
    run = make_run(runs_root, tamil_name="பிரியா")
    calls = []
    _stub_pipeline(monkeypatch, calls)
    r = runner.invoke(app, ["resume", str(run.path), "--yes"])
    assert r.exit_code == 0, r.output
    assert calls == ["generate", "score", "pick1"]
    assert "approved" in run.completed_stages()


def test_resume_skips_done_stages(runs_root, monkeypatch):
    run = make_run(runs_root)
    run.takes_dir.mkdir()
    (run.takes_dir / "take_01.wav").write_bytes(b"")
    run.scores_json.write_text(json.dumps([{"take": "take_01", "total": 1.0}]), encoding="utf-8")
    calls = []
    _stub_pipeline(monkeypatch, calls)
    r = runner.invoke(app, ["resume", run.name, "--yes"])
    assert r.exit_code == 0, r.output
    assert calls == ["pick1"]


def test_failure_prints_resume_command(runs_root, monkeypatch):
    run = make_run(runs_root)
    calls = []
    _stub_pipeline(monkeypatch, calls)

    def boom(*a, **k):
        cp._fail("Space call failed")

    monkeypatch.setattr(cp, "do_generate", boom)
    r = runner.invoke(app, ["resume", str(run.path), "--yes"])
    assert r.exit_code == 1
    assert "python -m paattu resume" in r.output


def test_resume_parses_existing_response_when_lyrics_missing(runs_root, monkeypatch):
    run = make_run(runs_root, ta="", tl="")
    (run.path / "response.txt").write_text(RESPONSE_TEMPLATE + RUN_TA + "=== TANGLISH ===\n" + RUN_TL, encoding="utf-8")
    calls = []
    _stub_pipeline(monkeypatch, calls)
    r = runner.invoke(app, ["resume", str(run.path), "--yes"])
    assert r.exit_code == 0, r.output
    assert run.lyrics_ta.exists() and run.lyrics_tanglish.exists()
    assert calls[0] == "generate"


def test_no_preview_text_prints_paths_not_lyrics(runs_root, monkeypatch):
    run = make_run(runs_root, tamil_name="பிரியா")
    _stub_pipeline(monkeypatch, [])
    r = runner.invoke(app, ["resume", str(run.path), "--no-preview-text"], input="y\nn\n1\n")
    assert r.exit_code == 0, r.output
    assert "lyrics.ta.txt" in r.output and not TAMIL_RE.search(r.output)
    run2 = make_run(runs_root, tamil_name="பிரியா")
    r2 = runner.invoke(app, ["resume", str(run2.path)], input="y\nn\n1\n")
    assert TAMIL_RE.search(r2.output)


# ----------------------------------------------------------------------------- 5. intro
def test_intro_inserted_at_generation():
    b = Brief(**BASE)
    assert b.structure[0] == "intro"
    job = build_job(SimpleNamespace(name="x"), b, 2, 1, "hf_space", RUN_TA, RUN_TL)
    for t in job["takes"]:
        assert t["lyrics"].startswith("[Intro]\n\n[Verse]")


def test_intro_not_duplicated():
    txt = "[intro]\n[verse]\nx\n"
    assert ensure_structure_intro(txt, STRUCT) == txt
    assert ensure_structure_intro("[verse]\nx\n", ["verse", "chorus"]) == "[verse]\nx\n"


def test_structure_warning_mentions_intro_insert():
    r = run_qa(RUN_TA, RUN_TL, name="Priya", tamil_name="பிரியா", expected_structure=STRUCT)
    assert any("[intro] will be added" in w for w in r.warnings)


# ----------------------------------------------------------------------------- 6. syllables
def test_syllable_warning_shows_line_text():
    r = run_qa(RUN_TA, RUN_TL, name="Priya", tamil_name="பிரியா", expected_structure=STRUCT)
    w = next(w for w in r.warnings if w.startswith("tanglish: [outro]") and "uneven" in w)
    assert "Indha naal pol ennaalum santhosham" in w and "Priya... vaazhga vaazhga" in w


# ----------------------------------------------------------------------------- 7/8. CLI
def test_help_lists_new_commands():
    r = runner.invoke(app, ["--help"])
    for cmd in ("resume", "report", "runs"):
        assert cmd in r.output


def test_doctor_prints_windows_tamil_tip():
    r = runner.invoke(app, ["doctor"], env={"COLUMNS": "200"})
    assert r.exit_code == 0 and "chcp 65001" in r.output and "Nirmala UI" in r.output


def test_setup_console_is_safe():
    config.setup_console()


def test_report_latest_and_named(runs_root):
    old = make_run(runs_root)
    old.report_file.write_text("# Run report: old\n\n## Overall: **FAIL**\n", encoding="utf-8")
    new = create_run(Brief(**{**BASE, "recipient_name": "Zed"}), root=runs_root)
    new.report_file.write_text("# Run report: new\n\n## Overall: **PASS**\n", encoding="utf-8")
    r = runner.invoke(app, ["report"])
    assert r.exit_code == 0 and "Run report: new" in r.output
    r = runner.invoke(app, ["report", old.name])
    assert "Run report: old" in r.output


def test_report_without_report_md_shows_qa(runs_root):
    run = make_run(runs_root, tamil_name="பிரியா")
    from paattu.lyrics_qa import qa_run

    qa_run(run)
    r = runner.invoke(app, ["report", str(run.path)])
    assert r.exit_code == 0 and "Lyrics QA: ok" in r.output and "resume" in r.output


def test_runs_lists_stage_and_result(runs_root):
    a = make_run(runs_root)
    a.set_flag("verdict", {"stage": "final", "pass": True, "take": "take_01", "checks": []})
    a.report_file.write_text("## Overall: **FAIL** (wording no longer matters)\n", encoding="utf-8")
    b = create_run(Brief(**{**BASE, "recipient_name": "Zed"}), root=runs_root)
    r = runner.invoke(app, ["runs"], env={"COLUMNS": "200"})
    assert r.exit_code == 0
    assert a.name in r.output and b.name in r.output and "PASS" in r.output and "lyrics" in r.output
