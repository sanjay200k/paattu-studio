from paattu import tamil
from paattu.lyrics_qa import LyricsQAError, run_qa
from tests.conftest import TAMIL_OK, TANGLISH_OK

import pytest

STRUCT = ["intro", "verse", "chorus", "outro"]


def qa(ta=TAMIL_OK, tl=TANGLISH_OK, **kw):
    kw.setdefault("name", "Priya")
    kw.setdefault("name_tamil", "பிரியா")
    kw.setdefault("expected_structure", STRUCT)
    return run_qa(ta, tl, **kw)


def test_good_lyrics_pass():
    r = qa()
    assert r.ok, r.errors
    r.raise_on_errors()


def test_name_missing_in_chorus_is_error():
    r = qa(ta=TAMIL_OK.replace("பிரியா பிரியா", "இன்று"), tl=TANGLISH_OK.replace("Priya Priya", "indru"))
    assert not r.ok
    assert any("chorus" in e and "Priya" in e for e in r.errors)
    with pytest.raises(LyricsQAError):
        r.raise_on_errors()


def test_name_once_is_not_enough():
    tl = TANGLISH_OK.replace("Priya Priya indru", "Priya indru").replace("Priya un", "Ivan un")
    r = qa(tl=tl)
    assert any(e.startswith("tanglish") and "1x" in e for e in r.errors)


def test_invalid_section_tag():
    r = qa(ta=TAMIL_OK.replace("[verse]", "[verse 1]"))
    assert any("invalid section tag" in e for e in r.errors)


def test_lines_before_first_tag():
    r = qa(ta="ஒரு வரி\n" + TAMIL_OK)
    assert any("before the first section tag" in e for e in r.errors)


def test_missing_chorus():
    ta = TAMIL_OK.replace("[chorus]", "[bridge]")
    r = qa(ta=ta)
    assert any("no [chorus]" in e for e in r.errors)


def test_structure_mismatch_is_warning():
    r = qa(expected_structure=["verse", "chorus"])
    assert r.ok and any("differs from preset" in w for w in r.warnings)


def test_banned_phrase(tmp_path):
    banned = tmp_path / "banned.txt"
    banned.write_text("# comment\nsirippu mazhai\n", encoding="utf-8")
    r = qa(banned_path=banned)
    assert any("banned phrase" in e for e in r.errors)


def test_english_ratio_threshold():
    heavy = TAMIL_OK.replace("கல்லூரி கேன்டீன் டீ நினைவு", "college canteen tea memory forever baby") \
                    .replace("இரவு முழுக்க சிரிப்பு மழை", "whole night laughing rain party")
    r = qa(ta=heavy)
    assert any("English words" in e for e in r.errors)
    light = TAMIL_OK.replace("கல்லூரி கேன்டீன்", "college கேன்டீன்")
    r2 = qa(ta=light)
    assert r2.ok and any("English words present" in w for w in r2.warnings)


def test_uneven_syllables_warn():
    ta = TAMIL_OK.replace("இரவு முழுக்க சிரிப்பு மழை",
                          "இரவு முழுக்க சிரிப்பு மழை பெய்தது எங்கள் வீட்டு முற்றத்தில் நெடுநேரம்")
    r = qa(ta=ta)
    assert any("uneven syllables" in w for w in r.warnings)


def test_tamil_and_tanglish_mismatch_warns():
    r = qa(tl=TANGLISH_OK.replace("vaazhga nee pallaandu\n", ""))
    assert any("differ" in w for w in r.warnings)


def test_syllable_counting():
    assert tamil.syllables_tamil("அம்மா") == 2      # அ ம் மா -> pulli not counted
    assert tamil.syllables_tamil("பிரியா") == 3
    assert tamil.syllables("amma") == 2
    assert tamil.syllables("") == 0


def test_normalize_strips_zero_width_and_punct():
    assert tamil.normalize("பிரியா‍, Hi!") == "பிரியா hi"
