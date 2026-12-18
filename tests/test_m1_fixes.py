"""Milestone 1 (v0.2): the known issues from docs/11_ROADMAP.md. No GPU needed."""
import json
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from paattu import cli_pipeline as cp
from paattu import config, score, tamil
from paattu import generate as G
from paattu.brief import Brief
from paattu.cli import app
from paattu.report import report_result, run_verdict, write_report
from paattu.runs import create_run, open_run, quote_path, short_ref
from tests.conftest import make_wav, needs_ffmpeg

runner = CliRunner()
BASE = dict(recipient_name="Priya", tamil_name="பிரியா", occasion="25th birthday", relationship="best friend",
            memories=["a", "b", "c"], preset="birthday", language="both", length="short", vocal="female")

# real whisper output for take_01 of runs/20261216-123731_birthday-priya (docs/06)
REAL_TRANSCRIPT = ("காலை சூர்யின் முன்னுக்காக உதிக்ச்சு, கால் திரும்மின் ரூந்தையில் சொல்லுகிறது சிறுப்பால நீ வீரு "
                   "நிறப்புவா, உன்னால் இன்று கொண்டாலுவும் வா, ஹெப்பி கல்த்தே பிரியா பிரியா, நூழந்து வாழ்க்க நீ பிரியா, "
                   "இந்தப் பாழ்க்கு உனக்கு மட்டும் தான், விரியா வாழ்க்க வாழ்க்க, இன்ன நார் போல் இன்ன நார்டும் சந்துஷ்ம்")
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
    monkeypatch.setattr(config, "whisper_settings", lambda: ("small", "cpu", "int8"))
    return root


def new_run(root, **kw):
    return create_run(Brief(**{**BASE, **kw}), root=root)


def words_from(text: str, step: float = 0.5, start: float = 10.0) -> list[dict]:
    return [{"word": w, "start": start + i * step, "end": start + (i + 1) * step - 0.05, "p": 0.9}
            for i, w in enumerate(text.replace(",", " ").split())]


# ----------------------------------------------------------------------------- 1. transcript cache by hash
def test_transcript_cache_keyed_by_audio_hash(runs_root, monkeypatch):
    run = new_run(runs_root)
    run.takes_dir.mkdir()
    take = run.takes_dir / "take_01.wav"
    take.write_bytes(b"first take")
    calls = []
    monkeypatch.setattr(score, "transcribe", lambda p, **kw: calls.append(p) or {"language": "ta", "text": f"t{len(calls)}", "words": []})
    assert score.get_transcript(run, take)["text"] == "t1"
    assert score.get_transcript(run, take)["text"] == "t1" and len(calls) == 1  # cached
    take.write_bytes(b"regenerated take, same file name")
    t = score.get_transcript(run, take)
    assert t["text"] == "t2" and len(calls) == 2  # new audio -> new transcript, old one ignored
    assert t["sha1"] == score.audio_sha1(take)[:16] and t["take"] == "take_01.wav"
    assert len(list((run.path / "transcripts").glob("*.json"))) == 2


def test_old_name_keyed_transcript_is_ignored(runs_root, monkeypatch):
    run = new_run(runs_root)
    run.takes_dir.mkdir()
    take = run.takes_dir / "take_01.wav"
    take.write_bytes(b"x")
    (run.path / "transcripts").mkdir()
    (run.path / "transcripts" / "take_01.json").write_text('{"text": "STALE", "words": []}', encoding="utf-8")
    monkeypatch.setattr(score, "transcribe", lambda p, **kw: {"language": "ta", "text": "fresh", "words": []})
    assert score.get_transcript(run, take)["text"] == "fresh"


def test_video_timing_cache_invalidated_by_hash(runs_root, monkeypatch):
    from paattu import video

    run = new_run(runs_root)
    run.lyrics_ta.write_text("[chorus]\nபிரியா பிரியா\nவாழ்க வாழ்க\n", encoding="utf-8")
    run.takes_dir.mkdir()
    take = run.takes_dir / "take_01.wav"
    take.write_bytes(b"a")
    seen = []

    def fake_tr(r, t, **kw):
        seen.append(score.audio_sha1(t))
        return {"words": words_from("பிரியா பிரியா வாழ்க வாழ்க")}
    monkeypatch.setattr(score, "get_transcript", fake_tr)
    monkeypatch.setattr("paattu.audio.analyze", lambda p: type("M", (), {"lead_silence": 0.0})())
    video.timed_lines_for(run, 1, 30.0)
    video.timed_lines_for(run, 1, 30.0)
    assert len(seen) == 1  # second call served from lyric_timing.json
    take.write_bytes(b"b")
    video.timed_lines_for(run, 1, 30.0)
    assert len(seen) == 2
    assert json.loads((run.path / "lyric_timing.json").read_text(encoding="utf-8"))["take_sha1"] == seen[-1]


# ----------------------------------------------------------------------------- 2. archive before regenerate
def fill_outputs(run):
    run.takes_dir.mkdir(exist_ok=True)
    for i in (1, 2):
        (run.takes_dir / f"take_{i:02d}.wav").write_bytes(b"old")
    (run.takes_dir / "meta.json").write_text("{}", encoding="utf-8")
    (run.path / "transcripts").mkdir(exist_ok=True)
    (run.path / "transcripts" / "abc_small.json").write_text("{}", encoding="utf-8")
    run.scores_json.write_text("[]", encoding="utf-8")
    run.scores_csv.write_text("take\n", encoding="utf-8")
    run.final_dir.mkdir(exist_ok=True)
    (run.final_dir / "final.wav").write_bytes(b"f")
    run.report_file.write_text("r", encoding="utf-8")
    run.set_flag("verdict", {"stage": "final", "pass": True})


def test_archive_moves_outputs(runs_root):
    run = new_run(runs_root)
    fill_outputs(run)
    dest = run.archive_outputs()
    assert dest.parent == run.path / "archive"
    for rel in ("takes/take_01.wav", "takes/take_02.wav", "takes/meta.json", "transcripts/abc_small.json",
                "scores.json", "scores.csv", "final/final.wav", "report.md"):
        assert (dest / rel).exists(), rel
        assert not (run.path / rel).exists(), rel
    assert run.flag("verdict") is None
    assert run.archive_outputs() is None  # nothing left to archive


def test_archive_replace_deletes(runs_root):
    run = new_run(runs_root)
    fill_outputs(run)
    assert run.archive_outputs(replace=True) is None
    assert not run.takes() and not (run.path / "archive").exists() and not run.final_dir.exists()


class FakeBackend:
    name = "hf_space"

    def __init__(self, fail=()):
        self.fail, self.jobs = set(fail), []

    def available(self):
        return True, "fake"

    def generate(self, job, out_dir):
        self.jobs.append(json.loads(json.dumps(job)))
        out_dir.mkdir(parents=True, exist_ok=True)
        only = set(job.get("only") or [])
        files = []
        for t in job["takes"]:
            if (only and t["index"] not in only) or t["index"] in self.fail:
                continue
            f = out_dir / f"take_{t['index']:02d}.wav"
            f.write_bytes(b"new")
            files.append(f)
        if not files:
            raise G.GenerationError("nothing")
        return files


def test_generate_archives_and_says_where(runs_root, monkeypatch):
    run = new_run(runs_root)
    run.lyrics_ta.write_text("[verse]\nகாலை\n[chorus]\nபிரியா பிரியா\n", encoding="utf-8")
    fill_outputs(run)
    fb = FakeBackend()
    monkeypatch.setattr(G, "get_backend", lambda name="auto": fb)
    r = runner.invoke(app, ["generate", run.name, "--takes", "2", "--override-qa"], env={"COLUMNS": "250"})
    assert r.exit_code == 0, r.output
    assert "Archived the previous takes" in r.output and "archive" in r.output
    arch = next((run.path / "archive").iterdir())
    assert (arch / "takes" / "take_01.wav").read_bytes() == b"old"
    assert (run.takes_dir / "take_01.wav").read_bytes() == b"new"


def test_generate_replace_deletes_without_archive(runs_root, monkeypatch):
    run = new_run(runs_root)
    run.lyrics_ta.write_text("[verse]\nகாலை\n[chorus]\nபிரியா பிரியா\n", encoding="utf-8")
    fill_outputs(run)
    monkeypatch.setattr(G, "get_backend", lambda name="auto": FakeBackend())
    r = runner.invoke(app, ["generate", run.name, "--takes", "2", "--override-qa", "--replace"])
    assert r.exit_code == 0, r.output
    assert not (run.path / "archive").exists() and "Deleted the previous takes" in r.output


def test_generator_script_keeps_other_takes(tmp_path):
    """colab_generate.py merges meta.json: takes not regenerated (resume --only) are kept."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("cg", config.GENERATOR_SCRIPT)
    cg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cg)
    (tmp_path / "take_01.wav").write_bytes(b"x")
    (tmp_path / "meta.json").write_text(json.dumps({"takes": [
        {"index": 1, "file": "take_01.wav", "status": "ok"}, {"index": 2, "file": "take_02.wav", "status": "ok"}]}))
    merged = cg.merge_results(tmp_path, [{"index": 3, "file": "take_03.wav", "status": "ok"}])
    assert [r["index"] for r in merged] == [1, 3]  # take_02 has no wav any more -> dropped
    src = config.GENERATOR_SCRIPT.read_text(encoding="utf-8")
    assert 'for f in a.out.glob("take_*.wav"):\n        f.unlink()' not in src  # no blanket delete


# ----------------------------------------------------------------------------- 3. Tanglish-only runs
def test_romanize_and_keys():
    assert tamil.romanize("காலை") == "kaalai"
    assert tamil.romanize("வாழ்க") == "vaazhka"
    assert tamil.phonetic_key("Vaazhga") == tamil.phonetic_key(tamil.romanize("வாழ்க"))
    assert tamil.latin_keys("பிரியா Priya") == ["piriya", "priya"]


def test_tanglish_only_recall_is_meaningful():
    strict_ta_vs_tl = score.word_recall(RUN_TL, REAL_TRANSCRIPT)  # old behaviour: Latin vs Tamil -> 0
    latin = score.word_recall(RUN_TL, REAL_TRANSCRIPT, mode="latin")
    assert strict_ta_vs_tl == 0.0
    assert 0.35 <= latin <= 0.9, latin
    assert score.word_recall(RUN_TL, "", mode="latin") == 0.0


def test_tanglish_only_name_heard():
    assert score.name_heard(REAL_TRANSCRIPT, ["Priya"])
    assert not score.name_heard("காலை சூரியன்", ["Priya"])


def test_score_run_tanglish_only_uses_latin(runs_root, monkeypatch):
    run = new_run(runs_root, language="tanglish")
    run.lyrics_tanglish.write_text(RUN_TL, encoding="utf-8")
    run.takes_dir.mkdir()
    (run.takes_dir / "take_01.wav").write_bytes(b"x")
    monkeypatch.setattr(score, "get_transcript", lambda r, t, **kw: {"text": REAL_TRANSCRIPT, "words": []})
    seen = {}

    def fake_audio(path, target, instrumental, lyrics="", transcript="", names=None, metrics=None, mode="tamil"):
        seen["mode"] = mode
        return score.TakeScore(take=path.stem, total=50.0, sub={}, metrics={}, recall=score.word_recall(lyrics, transcript, mode=mode))
    monkeypatch.setattr(score, "score_audio", fake_audio)
    res = score.score_run(run)
    assert seen["mode"] == "latin" and res[0].recall > 0.3


def test_video_lines_with_only_tanglish(runs_root):
    from paattu.video import build_timed_lines, lyric_texts

    run = new_run(runs_root, language="tanglish")
    run.lyrics_tanglish.write_text(RUN_TL, encoding="utf-8")
    main, sub = lyric_texts(run, run.brief())
    assert main == RUN_TL and sub == ""
    lines = build_timed_lines(main, "", words_from(REAL_TRANSCRIPT), 60.0)
    assert len(lines) == 10 and sum(l.matched for l in lines) >= 4


# ----------------------------------------------------------------------------- 4. hints
def test_short_ref_and_quoting(runs_root):
    a = new_run(runs_root)
    ref = short_ref(a)
    assert ref == a.name.split("_")[0].split("-")[1] and open_run(ref).path == a.path
    b = new_run(runs_root)  # same second -> same HHMMSS -> ambiguous -> full name
    assert short_ref(b) == b.name and short_ref(a) == a.name
    assert quote_path(Path("F:/AI automation/x")) == '"F:\\AI automation\\x"' or quote_path("F:/AI automation/x").startswith('"')
    assert quote_path("C:/plain") == "C:/plain"
    assert cp.resume_cmd(a) == f"python -m paattu resume {a.name}"


def test_next_hint_is_pasteable(runs_root, monkeypatch):
    run = new_run(runs_root)
    monkeypatch.setattr(cp, "do_score", lambda ref: (run, [{"take": "take_02", "total": 80.0}]))
    r = runner.invoke(app, ["score", run.name], env={"COLUMNS": "250"})
    assert f"python -m paattu pick {short_ref(run)} 2" in r.output
    assert "AI automation" not in r.output.split("Next:")[1]


# ----------------------------------------------------------------------------- 5. partial batches
@needs_ffmpeg
def test_hf_space_keeps_finished_takes_and_marks_failed(runs_root, monkeypatch, tmp_path):
    src = make_wav(tmp_path / "src.wav", "", ["sine=f=440:d=1:sample_rate=48000"])
    asked, failing = [], {102}

    class Client:
        def predict(self, api_name=None, **kw):
            seed = int(kw["param_13"])
            asked.append(seed)
            if seed in failing:  # take 3
                raise RuntimeError("ZeroGPU quota exceeded")
            return [str(src)] + [None] * 10 + [str(seed)]
    monkeypatch.setattr(G.HFSpaceBackend, "client", lambda self: Client())
    run = new_run(runs_root)
    run.lyrics_ta.write_text("[chorus]\nபிரியா பிரியா\n", encoding="utf-8")
    brief = run.brief()
    job = G.build_job(run, brief, 4, 100, "hf_space", "[chorus]\nபிரியா பிரியா\n", "")
    files = G.run_generation(run, job, G.HFSpaceBackend())
    assert [f.name for f in files] == ["take_01.wav", "take_02.wav", "take_04.wav"]
    meta = json.loads((run.takes_dir / "meta.json").read_text(encoding="utf-8"))
    assert [t["index"] for t in meta["failed"]] == [3] and "quota" in meta["failed"][0]["error"]
    assert run.missing_takes() == [3]
    asked.clear()
    failing.clear()
    job2 = run.read_json(run.job_file)
    job2["only"] = run.missing_takes()
    G.run_generation(run, job2, G.HFSpaceBackend())
    assert asked == [102] and run.missing_takes() == []
    meta = json.loads((run.takes_dir / "meta.json").read_text(encoding="utf-8"))
    assert [t["index"] for t in meta["takes"]] == [1, 2, 3, 4]


def test_resume_generates_only_missing_takes(runs_root, monkeypatch):
    run = new_run(runs_root)
    run.lyrics_ta.write_text("[verse]\nகாலை\n[chorus]\nபிரியா பிரியா\n", encoding="utf-8")
    fb = FakeBackend(fail={3})
    monkeypatch.setattr(G, "get_backend", lambda name="auto": fb)
    r = runner.invoke(app, ["generate", run.name, "--takes", "4", "--override-qa", "--seed", "10"])
    assert r.exit_code == 1 and "missing: take_03" in r.output and "resume" in r.output
    assert run.missing_takes() == [3] and "generate" not in run.completed_stages()
    fb.fail.clear()
    monkeypatch.setattr(cp, "do_score", lambda ref: (_ for _ in ()).throw(typer.Exit(5)))
    r = runner.invoke(app, ["resume", run.name, "--yes"])
    assert fb.jobs[-1]["only"] == [3] and fb.jobs[-1]["base_seed"] == 10
    assert (run.takes_dir / "take_01.wav").exists() and run.missing_takes() == []
    assert not (run.path / "archive").exists()  # partial resume never archives


# ----------------------------------------------------------------------------- 6. verdict in run.json
def test_verdict_saved_in_run_json_and_scores(runs_root):
    run = new_run(runs_root)
    rows = [{"take": "take_01", "total": 80.0, "recall": 0.8, "name_heard": True, "max_inner_silence": 0.0},
            {"take": "take_02", "total": 60.0, "recall": 0.3, "name_heard": True, "max_inner_silence": 0.0}]
    run.scores_json.write_text(json.dumps(rows), encoding="utf-8")
    write_report(run, rows)
    v = run.flag("verdict")
    assert v["stage"] == "pre-master" and v["pass"] is True and v["take"] == "take_01" and v["checks"]
    saved = json.loads(run.scores_json.read_text(encoding="utf-8"))
    assert [r["bar_pass"] for r in saved] == [True, False]
    run.report_file.write_text("totally different wording", encoding="utf-8")
    assert report_result(run) == "PASS (pre-master)"


def test_verdict_derived_for_old_runs(runs_root):
    run = new_run(runs_root)
    run.scores_json.write_text(json.dumps([{"take": "take_01", "total": 70.0, "recall": 0.5, "name_heard": True,
                                            "max_inner_silence": 0.0}]), encoding="utf-8")
    assert run.flag("verdict") is None
    assert report_result(run) == "FAIL (pre-master)"
    assert run_verdict(run)["take"] == "take_01" and run.flag("verdict")  # migrated into run.json


# ----------------------------------------------------------------------------- 7. new-brief
def test_new_brief_reasks_invalid_answers(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRIEFS_DIR", tmp_path)
    answers = ["nope", "birthday", "Priya", "", "", "", "", "", "m1", "m2", "m3", "",  # 4th "": accept Tamil guess
               "english", "tamil", "robot", "male", "long", "short", "fast", "300", "100"]
    r = runner.invoke(app, ["new-brief"], input="\n".join(answers) + "\n")
    assert r.exit_code == 0, r.output
    assert "not valid" in r.output and "Enter a number from 40 to 220" in r.output
    from paattu.brief import load_brief

    b = load_brief(next(tmp_path.glob("*.yaml")))
    assert (b.language, b.vocal, b.length, b.bpm) == ("tamil", "male", "short", 100)


# ----------------------------------------------------------------------------- 8-10. files
def test_requirements_gpu_only_demucs():
    text = (config.ROOT / "requirements-gpu.txt").read_text(encoding="utf-8")
    pkgs = [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    assert pkgs == ["demucs==4.0.1"]
    assert "pip install -e ..\\ACE-Step" not in text and "acestep-venv" in text


def test_env_example_has_all_settings():
    text = (config.ROOT / ".env.example").read_text(encoding="utf-8")
    for k in ("WHISPER_DEVICE", "PAATTU_DTYPE", "ARTIST_NAME", "PAATTU_DOWNLOADS"):
        assert f"\n{k}=" in text
    for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "HF_TOKEN"):
        assert f"\n{k}=\n" in text  # never a value in the example


def test_notebook_fetches_main_then_embedded():
    import importlib.util

    spec = importlib.util.spec_from_file_location("bn", config.ROOT / "scripts" / "build_colab_notebook.py")
    bn = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bn)
    assert bn.GITHUB_BRANCHES == ("main",)  # the old rebuild-v0.1 branch is not used any more
    assert bn.FETCH.index("for branch in BRANCHES") < bn.FETCH.index("shutil.copy(")
    nb = (config.NOTEBOOKS_DIR / "acestep_colab.ipynb").read_text(encoding="utf-8")
    assert "['main']" in nb and "rebuild-v0.1" not in nb


# ----------------------------------------------------------------------------- 11. manual message
def test_manual_reason(monkeypatch):
    from paattu import lyrics

    monkeypatch.setattr(lyrics, "_ollama_up", lambda: False)
    monkeypatch.setattr(lyrics, "_MANUAL_WHY", "")
    for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "LYRICS_BACKEND"):
        monkeypatch.delenv(k, raising=False)
    assert lyrics.manual_reason("manual", []) == "Manual lyrics mode (no LLM key found)"
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("LYRICS_BACKEND", "manual")
    assert lyrics.manual_reason("manual", []) == "Manual lyrics mode (LYRICS_BACKEND=manual)"
    assert "no LLM key" not in lyrics.manual_reason("manual", [])
    assert "failed" in lyrics.manual_reason("manual", ["gemini: HTTP 429"])


# ----------------------------------------------------------------------------- 12. presets
def test_structure_for_short_unchanged():
    from paattu.presets import load_preset

    assert load_preset("birthday").structure_for("short")[-1] == "outro"
    assert load_preset("reel_background").structure_for("short") == load_preset("reel_background").structure
