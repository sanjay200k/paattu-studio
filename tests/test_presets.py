import pytest
from pydantic import ValidationError

from paattu.presets import Preset, list_preset_names, load_all, load_preset

EXPECTED = {"birthday", "love", "family", "kuthu", "melody", "lofi", "folk_fusion",
            "creator_intro", "reel_background", "jingle"}


def test_all_presets_present_and_valid():
    assert EXPECTED <= set(list_preset_names())
    for p in load_all():
        assert p.style_tags and 40 <= p.bpm <= 220


def test_instrumental_flags():
    assert load_preset("reel_background").instrumental
    assert load_preset("jingle").instrumental
    assert not load_preset("love").instrumental


def test_structure_for_lengths():
    p = load_preset("birthday")
    assert p.structure_for("full") == p.structure
    assert p.structure_for("intro") == ["chorus"]
    short = p.structure_for("short")
    assert "verse" in short and "chorus" in short and len(short) < len(p.structure)


def test_explicit_structures_override():
    p = load_preset("creator_intro")
    assert p.structure_for("intro") == ["chorus"]


def test_invalid_section_rejected():
    with pytest.raises(ValidationError):
        Preset(name="x", style_tags="t", bpm=100, structure=["verse 1"])


def test_missing_preset():
    with pytest.raises(FileNotFoundError):
        load_preset("does_not_exist")
