from typer.testing import CliRunner

from paattu.cli import app

runner = CliRunner()


def test_help_lists_commands():
    r = runner.invoke(app, ["--help"])
    assert r.exit_code == 0
    for cmd in ("doctor", "new-brief", "lyrics", "generate", "score", "pick", "make", "presets", "space-info"):
        assert cmd in r.output


def test_presets_command():
    r = runner.invoke(app, ["presets"], env={"COLUMNS": "200"})
    assert r.exit_code == 0 and "kuthu" in r.output


def test_doctor_runs():
    r = runner.invoke(app, ["doctor"], env={"COLUMNS": "200"})
    assert r.exit_code == 0 and "ffmpeg" in r.output


def test_lyrics_rejects_invalid_brief(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("preset: birthday\nrecipient_name: X\nmemories: [one]\n", encoding="utf-8")
    r = runner.invoke(app, ["lyrics", str(bad), "--no-open"])
    assert r.exit_code == 1 and "exactly 3" in r.output
