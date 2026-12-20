"""scripts/build_docs_pdf.py builds the complete guide (PDF + HTML). Skipped without Edge/Chrome."""
import importlib.util
import os
import re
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


def test_beginner_chapters_come_first_and_links_to_them_work():
    b = load_builder()
    names = [p.name for p in b.doc_files()]
    assert names[:4] == ["big_picture.md", "recipes.md", "beginner_mistakes.md", "00_START_HERE.md"]
    assert all(p.exists() for p in b.doc_files())
    prefixes = [b.prefix_of(n) for n in [*names, "cheat_sheet.md"]]
    assert len(set(prefixes)) == len(prefixes), "two chapters would share their link ids"
    assert b.rewrite_href("recipes.md#make-an-english-song", "d00") == "#dre-make-an-english-song"
    assert b.rewrite_href("cheat_sheet.md", "d00") == "#dch"


def test_secret_scan_finds_keys_but_not_fonts():
    b = load_builder()
    fake = "gsk_" + "A1b2C3d4E5f6G7h8"
    assert b.find_secrets(f"key = {fake}")
    assert b.find_secrets("token hf_" + "abcdefghijKLMNOP")
    assert b.find_secrets("OPENAI sk-" + "proj1234567890abcd")
    assert not b.find_secrets("GROQ_API_KEY=gsk_... and hf_... are placeholders; risk-free; task-list")
    assert not b.find_secrets("src:url(data:font/ttf;base64,AAAA" + "gsk_" + "ABCDEFGHIJKLMNOP)")


def test_placeholders_are_filled():
    b = load_builder()
    b.PLACEHOLDERS["TEST_COUNT"] = "12 passed"
    assert b.fill_placeholders("Expected: `{{TEST_COUNT}}`.") == "Expected: `12 passed`."
    with pytest.raises(SystemExit):
        b.fill_placeholders("{{NO_SUCH_VALUE}}")


def test_headings_are_kept_with_the_next_block():
    b = load_builder()
    out = b.keep_with_next('<h2 id="a">A</h2>\n<p>text</p>\n<h3 id="b">B</h3>\n<pre class="code hl short"><code>x</code></pre>')
    assert out.count('<div class="keep">') == 2
    long_table = '<h2 id="t">T</h2>\n<div class="tbl"><table>' + "<tr><td>x</td></tr>" * 20 + "</table></div>"
    assert '<div class="keep">' not in b.keep_with_next(long_table)


def test_index_finds_whole_words_only():
    b = load_builder()
    pages = ["cover", "the seed is 7", "seedling", "a SEED here"]
    assert b.find_terms(pages, ["seed"], 1, 4) == {"seed": [2, 4]}
    assert "ACE-Step 1.5" in b.index_terms() and "make" in b.index_terms()


@pytest.mark.skipif(os.environ.get("PAATTU_DOCS_BUILDING") == "1",
                    reason="scripts/build_docs_pdf.py runs the tests; this build test would build the guide again")
def test_build_writes_non_empty_pdf_and_html(tmp_path):
    pytest.importorskip("websocket")
    pypdf = pytest.importorskip("pypdf")
    b = load_builder()
    if b.find_browser() is None:
        pytest.skip("no Microsoft Edge or Chrome on this PC")
    assert b.main(["--out-dir", str(tmp_path), "--no-tests"]) == 0
    pdf = tmp_path / "paattu-studio-guide.pdf"
    html = tmp_path / "paattu-studio-guide.html"
    assert pdf.read_bytes()[:5] == b"%PDF-"
    reader = pypdf.PdfReader(str(pdf))
    assert len(reader.pages) > 30
    assert len(reader.outline) >= 15  # cheat sheet + 12 docs + appendix + index
    text = html.read_text(encoding="utf-8")
    assert text.count("<svg") >= 5, "Mermaid diagrams were not drawn"
    assert "Appendix A" in text and "python -m paattu listen --help" in text
    assert "{{" not in text, "a placeholder was not filled"
    assert 'id="dch"' in text and ">Cheat sheet<" in text
    assert 'id="index"' in text and 'class="idx"' in text
    assert 'id="q"' in text and "<nav id=\"side\">" in text, "the browser sidebar with search is missing"
    assert re.search(r"<b>Git commit:</b> <code>[0-9a-f]{4,}", text) or "unknown" in text
    assert not re.search(r"<script[^>]+src=|<link[^>]+href=|url\(https?:", text), "the HTML must work offline"
    first = reader.pages[0].extract_text()
    assert "Last updated" in first
    # the cheat sheet is exactly one page: page 2, and the contents start on page 3
    assert "Cheat sheet" in reader.pages[1].extract_text() and "Contents" in reader.pages[2].extract_text()


def test_split_words_finds_names_broken_mid_word():
    b = load_builder()
    toks = {"preset", "recipient_name", "--clarity", "lyric_timing.json"}
    pages = ["| prese\nt\n| x", "recipient_\nname is fine", "make --takes 2 --\nclarity", "lyric_timing.\njson"]
    assert b.split_words(pages, toks) == [(1, "prese/t"), (3, "--/clarity"), (4, "lyric_timing./json")]
    assert b.split_words(["the preset\nis set"], toks) == []


def test_tables_wrap_code_only_at_safe_points():
    b = load_builder()
    out = b.code_breaks("<td><code>recipient_name --takes llama-3 run.json</code></td>")
    assert '<span class="nw">recipient_</span><wbr><span class="nw">name</span>' in out
    assert '<span class="nw">--takes</span>' in out and '<span class="nw">run.json</span>' in out
    assert '<span class="nw">llama-</span><wbr><span class="nw">3</span>' in out


def test_tables_get_row_ids_and_are_kept_together():
    b = load_builder()

    def table(n):
        return ('<div class="tbl"><table><thead><tr><th>a</th></tr></thead><tbody>'
                + "".join(f"<tr><td>{i}</td></tr>" for i in range(n)) + "</tbody></table></div>")
    short = b.group_tables(table(12), "d04")
    assert '<div class="tbl keep">' in short and 'id="d04-t1r12"' in short
    long = b.group_tables(table(20), "d04")
    assert long.count('<tbody class="keep">') == 2 and '<div class="tbl">' in long
    assert set(b.table_rows(long)) == {"d04-t1"} and len(b.table_rows(long)["d04-t1"]) == 20


def test_table_split_check():
    b = load_builder()
    ids = [f"d04-t1r{k}" for k in range(1, 6)]
    assert b.table_split_problems({i: 59 for i in ids}, {"d04-t1": ids}) == []
    split = {i: (58 if k < 3 else 59) for k, i in enumerate(ids)}
    assert b.table_split_problems(split, {"d04-t1": ids})  # 5 rows: never on two pages
    many = [f"d03-t2r{k}" for k in range(1, 21)]
    ok = {i: (10 if k < 12 else 11) for k, i in enumerate(many)}
    bad = {i: (10 if k < 18 else 11) for k, i in enumerate(many)}  # 2 rows alone on page 11
    assert b.table_split_problems(ok, {"t": many}) == [] and b.table_split_problems(bad, {"t": many})


def test_near_empty_pages_name_their_heading():
    b = load_builder()
    assert b.near_empty_pages(["cover", "x" * 500, "short page"]) == [(1, 5), (3, 9)]
    assert b.page_heading(3, [(1, "Start"), (2, "Comparison"), (9, "Later")]) == "Comparison"
