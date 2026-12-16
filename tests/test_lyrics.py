import json

import pytest

from paattu import lyrics as L
from paattu.brief import Brief, load_brief
from paattu import config
from tests.conftest import TAMIL_OK, TANGLISH_OK


@pytest.fixture
def brief():
    return load_brief(config.BRIEFS_DIR / "example_birthday.yaml")


def test_prompt_contains_rules(brief):
    p = L.build_prompt(brief)
    assert "Priya" in p and "TWICE" in p
    for m in brief.memories:
        assert m in p
    for tag in brief.structure:
        assert f"[{tag}]" in p
    assert '"tanglish"' in p


def test_parse_response_variants():
    payload = {"title": "T", "name_tamil": "பிரியா", "tamil": "a", "tanglish": "b"}
    assert L.parse_response(json.dumps(payload))["tamil"] == "a"
    assert L.parse_response("```json\n" + json.dumps(payload) + "\n```")["tanglish"] == "b"
    assert L.parse_response("Here you go:\n" + json.dumps(payload) + "\nEnjoy")["title"] == "T"
    assert L.parse_response("TAMIL:\nவரி\nTANGLISH:\nvari")["tanglish"] == "vari"
    with pytest.raises(L.LyricsBackendError):
        L.parse_response("no lyrics here")


def test_clean_normalises_tags():
    out = L._clean("[Verse 1]\nline\\n[CHORUS]\nx\n\n\n\n[Outro]")
    assert out.splitlines()[0] == "[verse]" and "[chorus]" in out and "[outro]" in out
    assert "\n\n\n" not in out


def test_generate_with_mock_backend(brief, tmp_path, monkeypatch):
    resp = json.dumps({"title": "T", "name_tamil": "பிரியா", "tamil": TAMIL_OK, "tanglish": TANGLISH_OK})
    monkeypatch.setitem(L.BACKENDS, "gemini", (lambda: True, lambda prompt: resp))
    lyr = L.generate_lyrics(brief, tmp_path, backend="gemini")
    assert lyr.backend == "gemini" and lyr.name_tamil == "பிரியா"
    assert (tmp_path / "prompt.txt").exists() and (tmp_path / "response.txt").read_text(encoding="utf-8") == resp


def test_failed_backend_falls_through_to_manual(brief, tmp_path, monkeypatch):
    def boom(prompt):
        raise L.LyricsBackendError("quota")
    monkeypatch.setitem(L.BACKENDS, "gemini", (lambda: True, boom))
    monkeypatch.setitem(L.BACKENDS, "groq", (lambda: False, boom))
    monkeypatch.setitem(L.BACKENDS, "ollama", (lambda: False, boom))
    resp = json.dumps({"tamil": TAMIL_OK, "tanglish": TANGLISH_OK})

    def paste(prompt_path, response_path):
        response_path.write_text(resp, encoding="utf-8")
    lyr = L.generate_lyrics(brief, tmp_path, backend="gemini", wait_for_paste=paste)
    assert lyr.backend == "manual"


def test_manual_without_callback_raises(brief, tmp_path, monkeypatch):
    for n in ("gemini", "groq", "ollama"):
        monkeypatch.setitem(L.BACKENDS, n, (lambda: False, None))
    with pytest.raises(L.LyricsBackendError, match="prompt.txt"):
        L.generate_lyrics(brief, tmp_path, backend="manual")


def test_instrumental_skips(tmp_path):
    with pytest.raises(L.LyricsBackendError, match="instrumental"):
        L.generate_lyrics(Brief(preset="jingle", title="x"), tmp_path)


def test_model_lyrics_language(brief):
    b = brief.model_copy(update={"language": "both"})
    assert L.model_lyrics(b, "TA", "TL", 0) == ("TA", "tamil")
    assert L.model_lyrics(b, "TA", "TL", 1) == ("TL", "tanglish")
    assert L.model_lyrics(brief.model_copy(update={"language": "tanglish"}), "TA", "TL", 0)[1] == "tanglish"
