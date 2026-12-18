"""The rating step inside make/resume, with REAL typed input (typer.prompt reads the CliRunner input).

Found in run 115951: the music player took the keyboard, the terminal only got Enter, and no rating
was saved without a word. Now every take says "saved" or "skipped", and if nothing was saved paattu
says so and offers to rate again."""
import json

from typer.testing import CliRunner

from paattu import cli_pipeline as cp
from paattu import listen as lis
from paattu.cli import app
from tests.test_fixes import RUN_TA
from tests.test_m1_fixes import new_run, runs_root  # noqa: F401

runner = CliRunner()


def scored_run(root):
    run = new_run(root)
    run.lyrics_ta.write_text(RUN_TA, encoding="utf-8")
    run.takes_dir.mkdir()
    for i in (1, 2):
        (run.takes_dir / f"take_{i:02d}.wav").write_bytes(b"x")
    rows = [{"take": f"take_{i:02d}", "total": t, "recall": 0.8, "recall_lenient": 0.8, "name_heard": True,
             "max_inner_silence": 0.0, "lufs": -14.0, "true_peak": -1.0, "duration": 60.0}
            for i, t in ((1, 90.0), (2, 80.0))]
    run.scores_json.write_text(json.dumps(rows), encoding="utf-8")
    run.mark_stage("score")
    return run


def fake_player_and_pick(monkeypatch):
    played, picked = [], []
    monkeypatch.setattr(lis, "play", lambda p: played.append(p.name))
    monkeypatch.setattr(cp, "do_pick", lambda run, take_n, *a, **k: picked.append(take_n))
    return played, picked


def test_make_rating_step_saves_ratings_and_they_rank_first(runs_root, monkeypatch):
    run = scored_run(runs_root)
    played, picked = fake_player_and_pick(monkeypatch)
    # rate now? y | take_01 clarity 2, overall 2 | take_02 5, 5 | pick: Enter = the suggested best
    r = runner.invoke(app, ["resume", run.name], input="y\n2\n2\n5\n5\n\n", env={"COLUMNS": "250"})
    assert r.exit_code == 0, r.output
    assert played == ["take_01.wav", "take_02.wav"]
    ratings = run.flag("ratings")
    assert ratings["take_01"]["clarity"] == 2 and ratings["take_02"]["overall"] == 5
    assert "saved: take_01 clarity 2, overall 2" in r.output and "saved: take_02" in r.output
    assert "No ratings saved" not in r.output
    assert picked == [2], "take_02 is rated higher, so it ranks first and is the default pick"
    assert "| take_02 | 5 (c5/o5) |" in run.report_file.read_text(encoding="utf-8")


def test_all_enter_warns_and_rating_again_is_saved(runs_root, monkeypatch):
    run = scored_run(runs_root)
    played, picked = fake_player_and_pick(monkeypatch)
    # y | all four answers empty (keys went to the player) | Rate again? Enter = yes | 4,4 | Enter, Enter | pick
    r = runner.invoke(app, ["resume", run.name], input="y\n\n\n\n\n\n4\n4\n\n\n\n", env={"COLUMNS": "250"})
    assert r.exit_code == 0, r.output
    assert "take_01 skipped (nothing typed)" in r.output
    assert "No ratings saved" in r.output and "Rate again?" in r.output
    assert played == ["take_01.wav", "take_02.wav", "take_01.wav", "take_02.wav"]
    assert set(run.flag("ratings")) == {"take_01"}
    assert picked == [1]


def test_listen_says_no_ratings_and_can_decline(runs_root, monkeypatch):
    run = scored_run(runs_root)
    fake_player_and_pick(monkeypatch)
    r = runner.invoke(app, ["listen", run.name, "--top", "1"], input="\n\nn\n", env={"COLUMNS": "250"})
    assert r.exit_code == 0, r.output
    assert "No ratings saved" in r.output
    assert run.flag("ratings") is None
