import pytest
import yaml
from pydantic import ValidationError

from paattu import config
from paattu.brief import Brief, load_brief, save_brief, slugify

BASE = dict(recipient_name="Priya", occasion="birthday", relationship="friend",
            memories=["a", "b", "c"], preset="birthday")


@pytest.mark.parametrize("name", ["example_birthday", "example_love", "example_creator_intro", "example_instrumental"])
def test_examples_load(name):
    b = load_brief(config.BRIEFS_DIR / f"{name}.yaml")
    assert b.length in {"intro", "short", "full"}
    assert b.structure


def test_defaults_from_preset():
    b = Brief(**BASE)
    assert b.length == "short"            # birthday default_length
    assert b.effective_bpm == 110
    assert b.pronunciation == "Priya"     # falls back to name
    assert b.target_seconds == 60


def test_bpm_override():
    assert Brief(**BASE, bpm=95).effective_bpm == 95
    with pytest.raises(ValidationError):
        Brief(**BASE, bpm=500)


def test_needs_three_memories():
    with pytest.raises(ValidationError, match="exactly 3"):
        Brief(**{**BASE, "memories": ["only one"]})


def test_blank_memories_are_dropped():
    with pytest.raises(ValidationError):
        Brief(**{**BASE, "memories": ["a", " ", "c"]})


def test_unknown_preset():
    with pytest.raises(ValidationError, match="unknown preset"):
        Brief(**{**BASE, "preset": "nope"})


def test_vocal_song_needs_name_and_vocal():
    with pytest.raises(ValidationError, match="recipient_name"):
        Brief(**{**BASE, "recipient_name": ""})
    with pytest.raises(ValidationError, match="vocal"):
        Brief(**BASE, vocal="none")


def test_bad_enums():
    with pytest.raises(ValidationError):
        Brief(**BASE, language="hindi")
    with pytest.raises(ValidationError):
        Brief(**BASE, length="long")


def test_instrumental_forces_no_vocal_and_no_memories():
    b = Brief(preset="reel_background", title="x", vocal="female")
    assert b.vocal == "none" and b.instrumental
    assert "inst" in b.structure


def test_roundtrip(tmp_path):
    b = Brief(**BASE, language="tamil")
    p = save_brief(b, tmp_path / "b.yaml")
    assert load_brief(p) == b
    assert yaml.safe_load(p.read_text(encoding="utf-8"))["language"] == "tamil"


def test_slug():
    assert slugify("Hello, Wörld!! 2") == "hello-world-2"
    assert Brief(**BASE).slug == "birthday-priya"
