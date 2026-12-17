"""scripts/build_docs_pdf.py builds the complete guide (PDF + HTML). Skipped without Edge/Chrome."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load_builder():
    spec = importlib.util.spec_from_file_location("build_docs_pdf", ROOT / "scripts" / "build_docs_pdf.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses look the module up here
    spec.loader.exec_module(mod)
    return mod


def test_doc_links_become_anchors():
    b = load_builder()
    assert b.slugify("Option reference (generated from --help)") == "option-reference-generated-from---help"
    assert b.rewrite_href("03_COMMANDS.md#server", "d04") == "#d03-server"
    assert b.rewrite_href("#play-the-songs", "d00") == "#d00-play-the-songs"
    assert b.rewrite_href("11_ROADMAP.md", "d00") == "#d11"
    assert b.rewrite_href("https://example.com/x", "d00") == "https://example.com/x"
    assert b.rewrite_href("#option-reference-generated-from---help", "d03") == f"#{b.APPENDIX_ID}"


def test_build_writes_non_empty_pdf_and_html(tmp_path):
    pytest.importorskip("websocket")
    pypdf = pytest.importorskip("pypdf")
    b = load_builder()
    if b.find_browser() is None:
        pytest.skip("no Microsoft Edge or Chrome on this PC")
    assert b.main(["--out-dir", str(tmp_path)]) == 0
    pdf = tmp_path / "paattu-studio-guide.pdf"
    html = tmp_path / "paattu-studio-guide.html"
    assert pdf.read_bytes()[:5] == b"%PDF-"
    reader = pypdf.PdfReader(str(pdf))
    assert len(reader.pages) > 30
    assert len(reader.outline) >= 13  # 12 docs + appendix
    text = html.read_text(encoding="utf-8")
    assert text.count("<svg") >= 3, "Mermaid diagrams were not drawn"
    assert "Appendix A" in text and "python -m paattu listen --help" in text
