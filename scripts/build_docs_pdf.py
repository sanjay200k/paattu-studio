"""Build the complete guide: docs/paattu-studio-guide.pdf and docs/paattu-studio-guide.html.

    python scripts\\build_docs_pdf.py                  # writes both files into docs\\
    python scripts\\build_docs_pdf.py --out-dir C:\\tmp  # somewhere else (used by the test)
    python scripts\\build_docs_pdf.py --edge "C:\\...\\chrome.exe"   # another Chromium browser

How it works (free tools only):
1. The beginner chapters (FRONT_DOCS) and docs/00..11 Markdown (+ docs/cheat_sheet.md, the page after
   the cover) -> HTML with markdown-it-py.
   Links between the docs become links inside the one file. The generated option reference at the
   end of docs/03 moves to Appendix A, which holds the real `--help` of every command.
   {{TEST_COUNT}} becomes the real result of `python -m pytest` (run by this script).
2. Mermaid diagrams are drawn to SVG by mermaid.js (scripts/vendor/mermaid.min.js, MIT) inside a
   headless Microsoft Edge (or Chrome), controlled over the DevTools protocol.
3. Edge prints the HTML to an A4 PDF. The table of contents gets its page numbers from a first
   print (from the PDF's link targets), then the PDF is printed again.
4. pypdf adds the running header / footer (guide title, chapter, page X of Y) and PDF bookmarks.
   An index (key terms -> pages) is made from the PDF's own text.
5. Checks (the build fails on an error): links, secrets (gsk_, hf_, sk- keys), diagram font size,
   pages with almost no text, headings left alone at the bottom of a page.

Needs: Edge or Chrome, and `pip install websocket-client pypdf` (in requirements.txt).
Tamil uses Noto Sans Tamil from assets/fonts/ (downloaded once if missing), embedded in both files.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DOCS = ROOT / "docs"
FONTS = ROOT / "assets" / "fonts"
MERMAID_JS = Path(__file__).resolve().parent / "vendor" / "mermaid.min.js"
MERMAID_URL = "https://cdn.jsdelivr.net/npm/mermaid@13.0.0/dist/mermaid.min.js"
OUT_NAME = "paattu-studio-guide"
TITLE = "paattu-studio - Complete Guide"
DESCRIPTION = "Make custom Tamil songs on your own PC: brief, lyrics, music, finished song, preview and videos."
CHEAT_SHEET = DOCS / "cheat_sheet.md"
GLOSSARY = DOCS / "09_GLOSSARY.md"
# beginner chapters, printed before 00 (prefixes from prefix_of() must stay unique: dbi, dre, dbe)
FRONT_DOCS = ["big_picture.md", "recipes.md", "beginner_mistakes.md"]
HELP_WIDTH = "88"  # columns of the --help boxes in the appendix (fits A4 at 8.5 pt)
OPTION_REF_HEADING = "## Option reference (generated from --help)"
APPENDIX_ID = "appendix-help"
INDEX_ID = "index"
PLACEHOLDERS: dict[str, str] = {}  # {{NAME}} in the Markdown -> value (filled by build())
SECRET_PATTERNS = [r"gsk_[A-Za-z0-9]{10,}", r"\bhf_[A-Za-z0-9]{10,}", r"\bsk-[A-Za-z0-9_\-]{10,}"]
CONTENT_WIDTH_PX = 665   # A4 minus 2 x 17 mm margins, in CSS px (96 per inch)
DIAGRAM_MAX_H_PX = 870   # the tallest a diagram may be on one page (230 mm)
MERMAID_FONT_PX = 16
MAX_DIAGRAM_SCALE = 0.85  # 16 px labels -> at most about 10 pt on paper, so diagrams don't fill pages
MIN_DIAGRAM_PT = 9.0
SHORT_CODE_LINES = 15
KEEP_TABLE_ROWS = 12  # a table with this many body rows or fewer is never split over two pages
EDGE_ROWS = 4         # a longer table never leaves fewer rows than this alone on a page
BREAK_AFTER = "_\\/-"  # inside table cells, code may wrap only after these and at spaces
NEAR_EMPTY_CHARS = 300

BROWSER_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/microsoft-edge", "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_browser(explicit: str | None = None) -> str | None:
    """Edge first, then Chrome/Chromium. None if nothing is installed."""
    for c in [explicit, os.environ.get("PAATTU_BROWSER")]:
        if c and Path(c).exists():
            return c
    for c in BROWSER_CANDIDATES:
        if Path(c).exists():
            return c
    for name in ("msedge", "chrome", "chromium", "google-chrome"):
        w = shutil.which(name)
        if w:
            return w
    return None


# --------------------------------------------------------------------------- Markdown -> HTML
def slugify(text: str) -> str:
    """GitHub's heading anchors: lower case, drop punctuation, spaces -> '-'."""
    return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")


def doc_files() -> list[Path]:
    return [DOCS / n for n in FRONT_DOCS] + sorted(DOCS.glob("[0-9][0-9]_*.md"))


def prefix_of(path_or_name: str) -> str:
    return "d" + Path(path_or_name).name[:2]


@dataclass
class Chapter:
    path: Path
    prefix: str
    title: str = ""
    html: str = ""
    headings: list[tuple[int, str, str]] = field(default_factory=list)  # (level, id, text)
    mermaid: list[str] = field(default_factory=list)


def _highlight(code: str, lang: str, _attrs) -> str:
    from pygments import highlight  # noqa: PLC0415
    from pygments.formatters import HtmlFormatter  # noqa: PLC0415
    from pygments.lexers import get_lexer_by_name  # noqa: PLC0415
    from pygments.util import ClassNotFound  # noqa: PLC0415

    lang = (lang or "").strip().lower()
    if lang == "mermaid":
        return f'<pre class="mermaid-src">{html.escape(code)}</pre>'
    try:
        lexer = get_lexer_by_name(lang) if lang and lang not in ("text", "txt") else None
    except ClassNotFound:
        lexer = None
    body = highlight(code, lexer, HtmlFormatter(nowrap=True)) if lexer else html.escape(code)
    short = " short" if code.rstrip("\n").count("\n") + 1 < SHORT_CODE_LINES else ""
    return f'<pre class="code hl{short}"><code>{body.rstrip()}</code></pre>'


def _markdown():
    from markdown_it import MarkdownIt  # noqa: PLC0415

    md = MarkdownIt("commonmark", {"html": True, "highlight": _highlight}).enable("table").enable("strikethrough")

    def code_inline(_self, tokens, idx, _options, _env):
        # allow line breaks after path separators etc., so long names wrap without splitting plain words
        text = html.escape(tokens[idx].content)
        long = len(text) > 12

        def piece(m):
            t = m.group(0)
            if m.group(1):  # an option such as --takes never breaks
                return f'<span class="nw">{t}</span>'
            # never after "." (file.mp3 stays whole)
            return re.sub(r"([\\/_=,|]+|(?<=\w)-+)(?=.)", r"\1<wbr>", t) if long else t
        return f"<code>{re.sub(rf'({OPTION_RE})|[^ ]+?(?=(?:{OPTION_RE})| |$)', piece, text)}</code>"

    md.add_render_rule("code_inline", code_inline)
    return md


def _plain(inline_token) -> str:
    return "".join(c.content for c in (inline_token.children or []) if c.type in ("text", "code_inline"))


def rewrite_href(href: str, prefix: str, ids: set[str] | None = None) -> str:
    """Links between the docs become anchors inside the one guide."""
    if re.match(r"^[a-z]+:", href):
        return href
    m = re.match(r"^(?:\./)?(\d\d_[^#/]+\.md|[a-z_]+\.md)?(?:#(.*))?$", href)
    if not m:
        return href
    file, frag = m.group(1), m.group(2)
    target = prefix_of(file) if file else prefix
    if frag == "option-reference-generated-from---help":
        return f"#{APPENDIX_ID}"
    return f"#{target}-{frag}" if frag else f"#{target}"


def fill_placeholders(text: str) -> str:
    """{{NAME}} -> PLACEHOLDERS[NAME]; a placeholder with no value is an error."""
    def put(m):
        if m.group(1) not in PLACEHOLDERS:
            raise SystemExit(f"no value for the placeholder {{{{{m.group(1)}}}}}")
        return PLACEHOLDERS[m.group(1)]
    return re.sub(r"\{\{([A-Z_]+)\}\}", put, text)


def keep_with_next(body: str) -> str:
    """Wrap a heading and the small block after it in <div class="keep">, which is never split, so a
    heading is never left alone at the bottom of a page."""
    small = (r'<p>.*?</p>|<pre class="[^"]*short[^"]*">.*?</pre>|<pre class="mermaid-src">.*?</pre>'
             r'|<blockquote>.*?</blockquote>|<div class="tbl"><table>.*?</table></div>|<ul>.*?</ul>|<ol[^>]*>.*?</ol>')

    def too_long(block: str) -> bool:
        if block.startswith('<div class="tbl">') and block.count("<tr>") > KEEP_TABLE_ROWS + 1:
            return True  # a long table may run over pages; its header row repeats
        return block.startswith(("<ul>", "<ol")) and (block.count("<li") > 8 or bool(re.search(r"<[uo]l", block[3:])))

    def wrap(m):
        block = m.group(3)
        return m.group(0) if too_long(block) else f'<div class="keep">{m.group(1)}\n{block}</div>'

    def lead(m):  # a bold lead-in line such as "**Which to use:**" stays with the block after it
        block = m.group(3)
        if too_long(block):
            return m.group(0)
        if m.group(2):  # the lead-in already closes a heading's keep block: extend that block
            return f"{m.group(1)}\n{block}</div>"
        return f'<div class="keep">{m.group(1)}\n{block}</div>'

    body = re.sub(rf'(<h([2-4])[^>]*>.*?</h\2>)\s*({small})', wrap, body, flags=re.S)
    return re.sub(rf'(<p><strong>[^<]{{1,60}}:</strong></p>)\s*(</div>)?\s*({small})', lead, body, flags=re.S)


def code_breaks(table: str) -> str:
    """Inside a table, code may wrap only after _ \\ / (a <wbr>), after "-" or at a space, never
    in the middle of a word: field names, commands and file names stay readable."""
    def put(m):
        out = []
        for part in re.split(r"( +)", re.sub(r"<[^>]+>", "", m.group(2))):
            if not part.strip():
                out.append(part)
                continue
            # each piece ends with a break character; "-" only after a letter or digit (never "--" / "takes")
            segs = [x for x in re.sub(r"([_\\/]|(?<=\w)-)", "\\1\x00", part).split("\x00") if x]
            out.append("<wbr>".join(f'<span class="nw">{seg}</span>' for seg in segs))
        return m.group(1) + "".join(out) + "</code>"
    return re.sub(r"(<code[^>]*>)(.*?)</code>", put, table, flags=re.S)


OPTION_RE = r"(?<![\w-])--?[A-Za-z][\w-]*"


def keep_options_whole(body: str) -> str:
    """In code blocks, an option such as --takes never wraps after its first dash."""
    def in_pre(m):
        return re.sub(r">([^<]*)<", lambda t: ">" + re.sub(OPTION_RE, r'<span class="nw">\g<0></span>', t.group(1)) + "<",
                      m.group(0))
    return re.sub(r"<pre[^>]*>.*?</pre>", in_pre, body, flags=re.S)


def group_tables(body: str, prefix: str) -> str:
    """Every body row gets an id (so the build can check on which page it lands). A table with at most
    KEEP_TABLE_ROWS rows is never split; a longer one keeps its first and last EDGE_ROWS rows together,
    so no page holds only a few of its rows."""
    n = 0

    def one(m):
        nonlocal n
        n += 1
        t = code_breaks(m.group(0))
        head, sep, rest = t.partition("<tbody>")
        if not sep:
            return t
        inner, _, tail = rest.partition("</tbody>")
        rows = re.findall(r"<tr>.*?</tr>", inner, flags=re.S)
        rows = [r.replace("<tr>", f'<tr id="{prefix}-t{n}r{k}">', 1) for k, r in enumerate(rows, 1)]
        if len(rows) <= KEEP_TABLE_ROWS:
            return (head.replace('<div class="tbl">', '<div class="tbl keep">', 1)
                    + "<tbody>\n" + "\n".join(rows) + "\n</tbody>" + tail)
        first, mid, last = rows[:EDGE_ROWS], rows[EDGE_ROWS:-EDGE_ROWS], rows[-EDGE_ROWS:]
        return (head + '<tbody class="keep">\n' + "\n".join(first) + "\n</tbody>\n<tbody>\n" + "\n".join(mid)
                + '\n</tbody>\n<tbody class="keep">\n' + "\n".join(last) + "\n</tbody>" + tail)

    return re.sub(r'<div class="tbl"><table>.*?</table></div>', one, body, flags=re.S)


def table_rows(html_text: str) -> dict[str, list[str]]:
    """table key (e.g. d05-t1) -> the ids of its body rows, in order."""
    out: dict[str, list[str]] = {}
    for rid in re.findall(r'<tr id="([^"]+-t\d+r\d+)"', html_text):
        out.setdefault(rid.rsplit("r", 1)[0], []).append(rid)
    return out


def convert(path: Path) -> Chapter:
    ch = Chapter(path, prefix_of(path.name))
    text = fill_placeholders(path.read_text(encoding="utf-8"))
    if path.name.startswith("03_") and OPTION_REF_HEADING in text:
        # the generated part becomes Appendix A; links to it already point there
        text = text.split(OPTION_REF_HEADING)[0].rstrip() + "\n"
    md = _markdown()
    tokens = md.parse(text)
    seen: dict[str, int] = {}
    for i, t in enumerate(tokens):
        if t.type == "heading_open":
            words = _plain(tokens[i + 1])
            base = slugify(words)
            n = seen.get(base, 0)
            seen[base] = n + 1
            slug = base if n == 0 else f"{base}-{n}"
            level = int(t.tag[1])
            hid = ch.prefix if level == 1 and not ch.title else f"{ch.prefix}-{slug}"
            if level == 1 and not ch.title:
                ch.title = words
            t.attrSet("id", hid)
            ch.headings.append((level, hid, words))
        if t.type == "inline":
            for c in t.children or []:
                if c.type == "link_open":
                    href = c.attrGet("href") or ""
                    new = rewrite_href(href, ch.prefix)
                    c.attrSet("href", new)
                    if new.startswith("http"):
                        c.attrSet("class", "ext")
        if t.type == "fence" and t.info.strip().lower() == "mermaid":
            ch.mermaid.append(t.content)
    body = md.renderer.render(tokens, md.options, {})
    body = re.sub(r"<li>\[ \] ", '<li class="task">&#9744; ', body)
    body = re.sub(r"<li>\[x\] ", '<li class="task">&#9745; ', body, flags=re.I)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = body.replace("<table>", '<div class="tbl"><table>').replace("</table>", "</table></div>")
    ch.html = group_tables(keep_with_next(keep_options_whole(body)), ch.prefix)
    return ch


def help_appendix() -> tuple[str, list[tuple[int, str, str]]]:
    """Appendix A: the real --help of the program and of every command."""
    import importlib.util  # noqa: PLC0415

    spec = importlib.util.spec_from_file_location("gen_command_docs", ROOT / "scripts" / "gen_command_docs.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    gen.WIDTH = HELP_WIDTH
    heads: list[tuple[int, str, str]] = [(1, APPENDIX_ID, "Appendix A: --help of every command")]
    parts = [f'<h1 id="{APPENDIX_ID}">Appendix A: --help of every command</h1>',
             "<p>This is the exact output of <code>python -m paattu &lt;command&gt; --help</code>, made by the "
             "program itself when this guide was built. Type the same command in PowerShell to see it on your PC.</p>"]
    for args in [[], *gen.command_names()]:
        name = " ".join(args)
        hid = f"help-{slugify(name) or 'paattu'}"
        label = f"python -m paattu {name} --help".replace("  ", " ")
        heads.append((2, hid, label))
        parts.append(f'<h2 id="{hid}"><code>{html.escape(label)}</code></h2>')
        parts.append(f'<pre class="code help"><code>{html.escape(gen.help_text(args))}</code></pre>')
    return "\n".join(parts), heads


# --------------------------------------------------------------------------- assemble
def font_face() -> str:
    try:
        from paattu.video import ensure_font  # noqa: PLC0415

        ensure_font()
    except Exception as e:  # noqa: BLE001  (offline: Tamil falls back to a Windows font)
        print(f"note: Noto Sans Tamil not available ({e}); Tamil uses a system font")
    css = []
    for weight, name in ((400, "NotoSansTamil-Regular.ttf"), (700, "NotoSansTamil-Bold.ttf")):
        f = FONTS / name
        if f.exists():
            b64 = base64.b64encode(f.read_bytes()).decode()
            css.append(f'@font-face{{font-family:"TamilNoto";font-weight:{weight};'
                       f'src:url(data:font/ttf;base64,{b64}) format("truetype");'
                       f"unicode-range:U+0B80-0BFF,U+200C-200D,U+25CC;}}")
    return "\n".join(css)


CSS = r"""
@page { size: A4; margin: 22mm 17mm 20mm 17mm; }
:root { --ink:#1b1f24; --muted:#5b6470; --line:#d0d7de; --code:#f4f6f8; --accent:#0b5cad; }
html { font-family: "TamilNoto", "Segoe UI", "Helvetica Neue", Arial, sans-serif; font-size: 11pt;
       line-height: 1.45; color: var(--ink); }
body { margin: 0; }
h1, h2, h3, h4 { line-height: 1.25; break-after: avoid; page-break-after: avoid; break-inside: avoid; }
h1 { font-size: 21pt; margin: 0 0 12pt; padding-bottom: 6pt; border-bottom: 2px solid var(--accent); color: var(--accent); }
h2 { font-size: 15pt; margin: 18pt 0 6pt; padding-bottom: 2pt; border-bottom: 1px solid var(--line); }
h3 { font-size: 12.5pt; margin: 14pt 0 4pt; }
h4 { font-size: 11pt; margin: 12pt 0 4pt; }
h2 code, h3 code { font-size: 0.9em; }
.keep { break-inside: avoid; page-break-inside: avoid; }
.keep > :last-child { margin-bottom: 0; }
p, li { orphans: 3; widows: 3; }
a { color: var(--accent); text-decoration: none; }
a.ext { text-decoration: underline; text-decoration-color: #9fbbe0; overflow-wrap: anywhere; }
code { font-family: "TamilNoto", Consolas, "Cascadia Mono", "Courier New", monospace; font-size: 9.3pt;
       background: var(--code); padding: 0 2px; border-radius: 3px; overflow-wrap: anywhere; }
pre { font-family: "TamilNoto", Consolas, "Cascadia Mono", "Courier New", monospace; font-size: 8.6pt;
      line-height: 1.35; background: var(--code); border: 1px solid #e1e5ea; border-radius: 4px;
      padding: 6pt 8pt; white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; }
pre.short { break-inside: avoid; page-break-inside: avoid; }
pre code { background: none; padding: 0; font-size: inherit; }
pre.help { font-size: 8.4pt; line-height: 1.25; }
blockquote { margin: 8pt 0; padding: 4pt 10pt; border-left: 3px solid var(--accent); background: #f3f7fc; color: #24303d;
             break-inside: avoid; }
.tbl { width: 100%; }
table { width: 100%; border-collapse: collapse; margin: 6pt 0 10pt; font-size: 9.6pt; line-height: 1.35; table-layout: auto; }
thead { display: table-header-group; }
th, td { border: 1px solid var(--line); padding: 3pt 5pt; vertical-align: top; text-align: left;
         overflow-wrap: normal; word-break: normal; hyphens: manual; }
th { background: #eef2f6; }
tr { break-inside: avoid; page-break-inside: avoid; }
td code, th code { font-size: 8.8pt; overflow-wrap: normal; word-break: normal; }
.nw { white-space: nowrap; }
.tbl.keep, tbody.keep { break-inside: avoid; page-break-inside: avoid; }
li.task { list-style: none; margin-left: -1.2em; }
hr { border: none; border-top: 1px solid var(--line); margin: 14pt 0; }
.diagram { margin: 8pt 0 12pt; break-inside: avoid; page-break-inside: avoid; text-align: center; }
.diagram svg { width: 100%; height: auto; max-height: 230mm; }
pre.mermaid-src { color: #a00; }
section.chapter { break-before: page; page-break-before: always; }
/* cover */
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; }
.cover .t1 { font-size: 32pt; font-weight: 700; color: var(--accent); margin: 0; line-height: 1.15; }
.cover .t2 { font-size: 16pt; color: var(--muted); margin: 10pt 0 26pt; }
.cover .ta { font-size: 20pt; margin: 0 0 30pt; }
.cover .meta { font-size: 11.5pt; border-top: 2px solid var(--accent); padding-top: 10pt; }
.cover .meta div { margin: 3pt 0; }
.cover .small { margin-top: 40pt; font-size: 9pt; color: var(--muted); }
/* cheat sheet: one page */
.cheat { font-size: 9.6pt; line-height: 1.32; }
.cheat h1 { font-size: 18pt; margin-bottom: 6pt; }
.cheat h2 { font-size: 12.5pt; margin: 10pt 0 4pt; }
.cheat p { margin: 3pt 0; }
.cheat pre { font-size: 8.1pt; line-height: 1.3; padding: 5pt 6pt; }
.cheat table { font-size: 9pt; margin: 3pt 0 4pt; }
.cheat td, .cheat th { padding: 2pt 4pt; }
/* table of contents */
.toc h1 { margin-bottom: 8pt; }
.toc ol { list-style: none; margin: 0; padding: 0; }
.toc li { margin: 0; break-inside: avoid; }
.toc a { display: flex; align-items: baseline; color: var(--ink); }
.toc .t { flex: 0 1 auto; }
.toc .dots { flex: 1 1 auto; border-bottom: 1px dotted #9aa4ae; margin: 0 4pt; transform: translateY(-3pt); min-width: 12pt; }
.toc .pn { flex: 0 0 auto; min-width: 18pt; text-align: right; font-variant-numeric: tabular-nums; }
.toc li.l1 { margin-top: 4pt; font-weight: 700; font-size: 10.6pt; break-after: avoid; }
.toc li.l2 { padding-left: 16pt; font-size: 9.4pt; line-height: 1.24; }
/* index */
.idx { columns: 2; column-gap: 10mm; font-size: 9.4pt; line-height: 1.4; }
.idx .letter { font-weight: 700; color: var(--accent); margin: 6pt 0 2pt; break-after: avoid; }
.idx div.e { break-inside: avoid; padding-left: 10pt; text-indent: -10pt; }
.idx .pg { color: var(--muted); font-variant-numeric: tabular-nums; }
nav#side { display: none; }
@media screen {
  body { margin: 0; padding: 0 0 80px 310px; background: #fff; }
  main { max-width: 900px; margin: 0 auto; padding: 0 28px; }
  section.chapter { border-top: 3px solid var(--line); margin-top: 48px; padding-top: 16px; }
  .cover { height: auto; padding: 60px 0 30px; }
  .toc .pn, .toc .dots { display: none; }
  .toc a:hover .t { text-decoration: underline; }
  .idx .pg { display: none; }
  .diagram svg { max-height: none; }
  nav#side { display: block; position: fixed; top: 0; left: 0; bottom: 0; width: 290px; overflow-y: auto;
             background: #f6f8fa; border-right: 1px solid var(--line); padding: 12px 12px 40px; box-sizing: border-box;
             font-size: 10pt; line-height: 1.35; }
  nav#side .ttl { font-weight: 700; color: var(--accent); margin: 2px 0 8px; }
  nav#side input { width: 100%; box-sizing: border-box; padding: 6px 8px; font: inherit; border: 1px solid #b8c2cc; border-radius: 4px; }
  nav#side .hint { color: var(--muted); font-size: 8.8pt; margin: 4px 0 8px; }
  nav#side ol { list-style: none; margin: 0; padding: 0; }
  nav#side li a { display: block; padding: 2px 4px; color: var(--ink); border-radius: 3px; }
  nav#side li a:hover, nav#side li a.on { background: #e3ebf5; }
  nav#side li.l1 { font-weight: 700; margin-top: 6px; }
  nav#side li.l2 { padding-left: 12px; font-size: 9.4pt; }
  nav#side li.l2.hide { display: none; }
  #results .r { display: block; padding: 5px 4px; border-bottom: 1px solid #e3e7eb; color: var(--ink); cursor: pointer; }
  #results .r b { color: var(--accent); font-weight: 600; display: block; }
  #results .r span { font-size: 9pt; color: #39424c; }
  #results mark, .flash { background: #fff1a8; }
  @media (max-width: 860px) { body { padding-left: 0; } nav#side { position: static; width: auto; max-height: 45vh; } }
}
@media print { nav#side { display: none !important; } }
"""


def pygments_css() -> str:
    from pygments.formatters import HtmlFormatter  # noqa: PLC0415

    return HtmlFormatter(style="default").get_style_defs(".hl")


def toc_html(entries: list[tuple[int, str, str]], pages: dict[str, int] | None) -> str:
    rows = []
    for level, hid, text in entries:
        pn = str(pages.get(hid, "")) if pages else ""
        rows.append(f'<li class="l{level}"><a href="#{hid}"><span class="t">{html.escape(text)}</span>'
                    f'<span class="dots"></span><span class="pn">{pn}</span></a></li>')
    return '<section class="chapter toc" id="toc"><h1>Contents</h1><ol>' + "\n".join(rows) + "</ol></section>"


def git_info() -> tuple[str, bool]:
    """(short commit hash, True if the docs or this script have changes that are not committed yet)."""
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, timeout=30, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "docs", "scripts/build_docs_pdf.py",
                                ":(exclude)docs/paattu-studio-guide.*"],
                               cwd=ROOT, capture_output=True, text=True, timeout=30).stdout.strip()
        return head or "unknown", bool(dirty)
    except Exception:  # noqa: BLE001  (no git, or not a git folder)
        return "unknown", False


def cover_html(version: str, today: str, commit: str = "unknown", dirty: bool = False) -> str:
    built = f"<code>{html.escape(commit)}</code>" + (" plus changes not committed yet" if dirty else "")
    return f"""<section class="cover" id="cover">
<p class="t1">{html.escape(TITLE)}</p>
<p class="t2">{html.escape(DESCRIPTION)}</p>
<p class="ta">பாட்டு (paattu) = song</p>
<div class="meta">
<div><b>Version:</b> v{version}</div>
<div><b>Last updated:</b> {today}</div>
<div><b>Git commit:</b> {built}</div>
<div><b>Contents:</b> cheat sheet, big picture, recipes, beginner mistakes, docs 00 to 11, Appendix A (--help of every command), index</div>
</div>
<p class="small">Built from the Markdown files in <code>docs\\</code> by <code>python scripts\\build_docs_pdf.py</code>.
The Markdown files are the source: edit them, then build this guide again.</p>
</section>"""


# --------------------------------------------------------------------------- index
def index_terms() -> list[str]:
    """Key terms: every term in the glossary, plus every command name."""
    terms: list[str] = []
    for m in re.finditer(r"^\| \*\*(.+?)\*\* \|", GLOSSARY.read_text(encoding="utf-8"), flags=re.M):
        term = re.sub(r"\s*\(.*?\)\s*", " ", m.group(1)).strip()  # "bfloat16 (bf16)" -> "bfloat16"
        if len(term) >= 2:
            terms.append(term)
    try:
        import importlib.util  # noqa: PLC0415

        spec = importlib.util.spec_from_file_location("gen_command_docs", ROOT / "scripts" / "gen_command_docs.py")
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        terms += sorted({a[0] for a in gen.command_names()} | {" ".join(a) for a in gen.command_names()})
    except Exception as e:  # noqa: BLE001
        print(f"note: command names not in the index ({e})")
    seen, out = set(), []
    for t in terms:
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return sorted(out, key=lambda s: s.lower().lstrip("-."))


def find_terms(page_text: list[str], terms: list[str], first: int, last: int, most: int = 8) -> dict[str, list[int]]:
    """term -> the pages (1-based, first..last) whose text has it as a whole word."""
    norm = [re.sub(r"\s+", " ", t).lower() for t in page_text]
    out: dict[str, list[int]] = {}
    for term in terms:
        pat = re.compile(r"(?<![\w-])" + re.escape(term.lower()) + r"(?![\w-])")
        hits = [i + 1 for i in range(first - 1, min(last, len(norm))) if pat.search(norm[i])]
        if hits:
            out[term] = hits[:most]
    return out


def index_html(found: dict[str, list[int]] | None) -> str:
    parts = [f'<section class="chapter" id="sec-index"><h1 id="{INDEX_ID}">Index</h1>',
             "<p>Key terms and the PDF pages where they are used (at most 8 pages each). The glossary "
             '(<a href="#d09">09</a>) explains every term. In the browser, click a term to search for it.</p>',
             '<div class="idx">']
    letter = ""
    for term, pages in sorted((found or {}).items(), key=lambda kv: kv[0].lower().lstrip("-.")):
        first = term.lstrip("-.")[:1].upper()
        if first != letter:
            letter = first
            parts.append(f'<div class="letter">{html.escape(letter)}</div>')
        q = urllib.parse.quote(term)
        parts.append(f'<div class="e"><a href="#search={q}">{html.escape(term)}</a> '
                     f'<span class="pg">{", ".join(map(str, pages))}</span></div>')
    parts.append("</div></section>")
    return "\n".join(parts)


# --------------------------------------------------------------------------- browser sidebar + search
SIDEBAR_JS = r"""
(function () {
  const q = document.getElementById('q'), res = document.getElementById('results'), toc = document.getElementById('sidetoc');
  const items = [];
  let head = null;
  document.querySelectorAll('main h1, main h2, main h3, main h4, main p, main li, main td, main pre').forEach(el => {
    if (/^H[1-4]$/.test(el.tagName)) head = el;
    if (el.closest('.toc') || el.closest('.idx') || el.querySelector('p, li, td, pre')) return;  // no doubles
    items.push({el: el, head: head, text: el.textContent.replace(/\s+/g, ' ')});
  });
  function esc(s) { return s.replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c])); }
  function run() {
    const words = q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) { res.innerHTML = ''; toc.style.display = ''; return; }
    toc.style.display = 'none';
    const hits = items.filter(it => { const t = it.text.toLowerCase(); return words.every(w => t.includes(w)); });
    const shown = hits.slice(0, 60);
    res.innerHTML = '<div class="hint">' + hits.length + ' found' + (hits.length > 60 ? ' (first 60 shown)' : '') + '</div>';
    shown.forEach(it => {
      const t = it.text, i = Math.max(0, t.toLowerCase().indexOf(words[0]) - 50);
      let snip = esc((i ? '...' : '') + t.substr(i, 160) + (t.length > i + 160 ? '...' : ''));
      words.forEach(w => { if (w.length > 1) snip = snip.replace(new RegExp('(' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi'), '<mark>$1</mark>'); });
      const a = document.createElement('a');
      a.className = 'r';
      a.innerHTML = '<b>' + esc(it.head ? it.head.textContent : '') + '</b><span>' + snip + '</span>';
      a.onclick = () => { it.el.scrollIntoView({block: 'center'}); it.el.classList.add('flash');
                          setTimeout(() => it.el.classList.remove('flash'), 1800); };
      res.appendChild(a);
    });
  }
  q.addEventListener('input', run);
  function fromHash() {
    const m = location.hash.match(/^#search=(.*)$/);
    if (m) { q.value = decodeURIComponent(m[1]); run(); q.focus(); }
  }
  window.addEventListener('hashchange', fromHash);
  fromHash();
  document.addEventListener('keydown', e => { if (e.key === '/' && document.activeElement !== q) { e.preventDefault(); q.focus(); } });
})();
"""


def sidebar_html(entries: list[tuple[int, str, str]]) -> str:
    rows = [f'<li class="l{lvl}"><a href="#{hid}">{html.escape(txt)}</a></li>' for lvl, hid, txt in entries]
    return ('<nav id="side"><div class="ttl">paattu-studio guide</div>'
            '<input id="q" type="search" placeholder="Search the guide..." aria-label="Search the guide">'
            '<div class="hint">Type words to search. Press / to jump here.</div>'
            '<div id="results"></div><ol id="sidetoc">' + "".join(rows) + "</ol></nav>")


# --------------------------------------------------------------------------- assemble
def diagram_scale(svg: str) -> tuple[float, float, float]:
    """(viewBox width, height, scale on the printed page) of a Mermaid SVG."""
    box = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg)
    w, h = (float(box.group(1)), float(box.group(2))) if box else (CONTENT_WIDTH_PX, DIAGRAM_MAX_H_PX)
    return w, h, min(MAX_DIAGRAM_SCALE, CONTENT_WIDTH_PX / w, DIAGRAM_MAX_H_PX / h)


def diagram_pt(svg: str) -> float:
    """The smallest diagram text size on paper, in points (Mermaid draws labels at MERMAID_FONT_PX)."""
    return MERMAID_FONT_PX * diagram_scale(svg)[2] * 0.75


def assemble(chapters: list[Chapter], appendix: str, toc_entries, pages, svgs: list[str], version: str,
             today: str, fonts: str, cheat: Chapter | None = None, index: str = "", commit: str = "unknown",
             dirty: bool = False, screen: bool = False) -> str:
    it = iter(enumerate(svgs, 1))

    def put_svg(_m):
        i, svg = next(it)
        w, _h, scale = diagram_scale(svg)
        return f'<div class="diagram" id="diagram-{i}" style="max-width:{w * scale:.0f}px;margin-left:auto;margin-right:auto">{svg}</div>'

    body = [cover_html(version, today, commit, dirty)]
    if cheat is not None:
        body.append(f'<section class="chapter cheat" id="sec-{cheat.prefix}">{cheat.html}</section>')
    body.append(toc_html(toc_entries, pages))
    if not screen:  # invisible links, so the PDF records where every diagram and heading is (for the checks)
        targets = [f"diagram-{i}" for i in range(1, len(svgs) + 1)]
        targets += [hid for ch in chapters for lvl, hid, _ in ch.headings if lvl >= 3]
        targets += [rid for ch in chapters + ([cheat] if cheat else []) for ids in table_rows(ch.html).values()
                    for rid in ids]
        body.append('<p style="height:0;margin:0;overflow:hidden">'
                    + "".join(f'<a href="#{t}">.</a>' for t in targets) + "</p>")
    for ch in chapters:
        h = re.sub(r'<pre class="mermaid-src">.*?</pre>', put_svg, ch.html, flags=re.S) if svgs else ch.html
        body.append(f'<section class="chapter" id="sec-{ch.prefix}">{h}</section>')
    body.append(f'<section class="chapter">{appendix}</section>')
    if index:
        body.append(index)
    side = sidebar_html(toc_entries) if screen else ""
    script = f"<script>{SIDEBAR_JS}</script>" if screen else ""
    return (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">\n<title>{html.escape(TITLE)}</title>\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<style>\n{fonts}\n{CSS}\n{pygments_css()}\n</style></head>\n<body>\n{side}\n<main>\n"
            + "\n".join(body) + f"\n</main>\n{script}\n</body></html>\n")


# --------------------------------------------------------------------------- headless browser (DevTools protocol)
class Browser:
    def __init__(self, exe: str):
        import websocket  # noqa: PLC0415

        self.tmp = Path(tempfile.mkdtemp(prefix="paattu-docs-"))
        profile = self.tmp / "profile"
        self.proc = subprocess.Popen(
            [exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
             "--disable-extensions", "--disable-sync", "--remote-debugging-port=0",
             f"--user-data-dir={profile}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port_file = profile / "DevToolsActivePort"
        deadline = time.time() + 60
        while not (port_file.exists() and port_file.read_text().strip()):
            if self.proc.poll() is not None or time.time() > deadline:
                self.close()
                raise RuntimeError(f"the browser did not start: {exe}")
            time.sleep(0.2)
        port = port_file.read_text().split()[0]
        targets = []
        while not targets and time.time() < deadline:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=10) as r:  # noqa: S310
                targets = [t for t in json.load(r) if t.get("type") == "page"]
            time.sleep(0.1)
        self.ws = websocket.create_connection(targets[0]["webSocketDebuggerUrl"], timeout=300,
                                              suppress_origin=True, enable_multithread=False)
        self.ws.settimeout(300)
        self._id = 0
        self.call("Page.enable")

    def call(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        my = self._id
        self.ws.send(json.dumps({"id": my, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == my:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def evaluate(self, expr: str):
        r = self.call("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        if r.get("exceptionDetails"):
            d = r["exceptionDetails"]
            raise RuntimeError(f"JavaScript error: {d.get('exception', {}).get('description') or d.get('text')}")
        return r.get("result", {}).get("value")

    def open(self, file: Path) -> None:
        self.call("Page.navigate", {"url": file.resolve().as_uri()})
        deadline = time.time() + 120
        while self.evaluate("document.readyState") != "complete":
            if time.time() > deadline:
                raise RuntimeError(f"page did not load: {file}")
            time.sleep(0.1)
        self.evaluate("document.fonts.ready.then(() => true)")

    def pdf(self, file: Path) -> bytes:
        self.open(file)
        r = self.call("Page.printToPDF", {"printBackground": True, "preferCSSPageSize": True,
                                          "displayHeaderFooter": False, "generateTaggedPDF": True})
        return base64.b64decode(r["data"])

    def wide_tables(self) -> list[str]:
        """Ids of the first row of tables wider than the A4 text width (call after pdf(): print layout)."""
        self.call("Emulation.setEmulatedMedia", {"media": "print"})
        self.call("Emulation.setDeviceMetricsOverride", {"width": CONTENT_WIDTH_PX, "height": 1100,
                                                          "deviceScaleFactor": 1, "mobile": False})
        try:
            return self.evaluate("""[...document.querySelectorAll('div.tbl')].filter(d => {
                const t = d.querySelector('table');
                return t.getBoundingClientRect().width > document.querySelector('main').clientWidth + 1;
              }).map(d => (d.querySelector('tbody tr[id]') || {}).id || d.textContent.slice(0, 40))""")
        finally:
            self.call("Emulation.clearDeviceMetricsOverride")
            self.call("Emulation.setEmulatedMedia", {"media": ""})

    def close(self) -> None:
        try:
            self.call("Browser.close")
        except Exception:  # noqa: BLE001
            pass
        try:
            self.ws.close()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.proc.wait(timeout=15)
        except Exception:  # noqa: BLE001
            self.proc.kill()
        shutil.rmtree(self.tmp, ignore_errors=True)


def ensure_mermaid() -> Path:
    if not MERMAID_JS.exists():
        print(f"downloading mermaid.js -> {MERMAID_JS}")
        MERMAID_JS.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(MERMAID_URL, timeout=60) as r:  # noqa: S310
            MERMAID_JS.write_bytes(r.read())
    return MERMAID_JS


def render_mermaid(br: Browser, sources: list[str], fonts: str) -> list[str]:
    """Every Mermaid diagram -> an SVG string (so the HTML and PDF need no JavaScript)."""
    if not sources:
        return []
    page = br.tmp / "mermaid.html"
    page.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{fonts}</style>"
                    f"<script src='{ensure_mermaid().as_uri()}'></script></head><body></body></html>",
                    encoding="utf-8")
    br.open(page)
    js = """(async (codes) => {
      mermaid.initialize({startOnLoad: false, theme: 'neutral', securityLevel: 'strict',
        fontFamily: '"Segoe UI", "TamilNoto", Arial, sans-serif',
        themeVariables: {fontSize: '%dpx'},
        flowchart: {htmlLabels: false, useMaxWidth: true, curve: 'basis', nodeSpacing: 30, rankSpacing: 40}});
      const out = [];
      for (let i = 0; i < codes.length; i++) {
        const r = await mermaid.render('diagram' + i, codes[i]);
        out.push(r.svg);
      }
      return out;
    })(%s)""" % (MERMAID_FONT_PX, json.dumps(sources))
    return br.evaluate(js)


# --------------------------------------------------------------------------- PDF post-processing
def dest_pages(pdf: bytes) -> tuple[dict[str, int], int]:
    """Named destinations (the HTML ids that are link targets) -> 1-based page; and the page count."""
    from pypdf import PdfReader  # noqa: PLC0415

    r = PdfReader(io.BytesIO(pdf))
    out = {}
    for name, d in r.named_destinations.items():
        try:
            out[str(name).lstrip("/")] = r.get_destination_page_number(d) + 1
        except Exception:  # noqa: BLE001
            pass
    return out, len(r.pages)


def landscape_pages(pdf: bytes) -> list[bool]:
    from pypdf import PdfReader  # noqa: PLC0415

    return [float(p.mediabox.width) > float(p.mediabox.height) for p in PdfReader(io.BytesIO(pdf)).pages]


def overlay_html(n: int, chapter_of: list[str], fonts: str, version: str, landscape: list[bool]) -> str:
    pages = []
    for i in range(1, n + 1):
        cls = "pg land" if landscape[i - 1] else "pg"
        if i == 1:
            pages.append(f'<div class="{cls}"></div>')
            continue
        chap = html.escape(chapter_of[i - 1])
        pages.append(f'<div class="{cls}"><div class="hd"><span>{html.escape(TITLE)}</span><span>{chap}</span></div>'
                     f'<div class="ft"><span>paattu-studio v{version}</span><span>Page {i} of {n}</span></div></div>')
    css = (fonts + '@page{size:A4;margin:0}@page land{size:A4 landscape;margin:0}html,body{margin:0;padding:0}'
           '.pg{width:210mm;height:296.9mm;position:relative;overflow:hidden;break-after:page}'
           '.pg.land{page:land;width:296.9mm;height:209.9mm}'
           '.pg:last-child{break-after:auto}'
           '.hd,.ft{position:absolute;left:17mm;right:17mm;display:flex;justify-content:space-between;'
           'font:8.5pt "TamilNoto","Segoe UI",Arial,sans-serif;color:#5b6470}'
           '.hd{top:10mm;border-bottom:0.6pt solid #c9d1d9;padding-bottom:1.5mm}'
           '.ft{bottom:9mm;border-top:0.6pt solid #c9d1d9;padding-top:1.5mm}')
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{''.join(pages)}</body></html>"


def finish_pdf(body: bytes, overlay: bytes, outline: list[tuple[int, str, int]], version: str) -> bytes:
    from pypdf import PdfReader, PdfWriter  # noqa: PLC0415

    w = PdfWriter(clone_from=PdfReader(io.BytesIO(body)))
    ov = PdfReader(io.BytesIO(overlay))
    if len(ov.pages) != len(w.pages):
        raise RuntimeError(f"overlay has {len(ov.pages)} pages, the guide {len(w.pages)}")
    for i in range(1, len(w.pages)):
        a, b = w.pages[i].mediabox, ov.pages[i].mediabox
        if abs(float(a.width) - float(b.width)) > 2 or abs(float(a.height) - float(b.height)) > 2:
            raise RuntimeError(f"page {i + 1}: overlay size {b} does not match {a}")
        w.pages[i].merge_page(ov.pages[i])
        w.pages[i].compress_content_streams()  # merge_page leaves the page uncompressed
    w.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
    parent = None
    for level, title, page in outline:
        if level == 1:
            parent = w.add_outline_item(title=title, page_number=page - 1)
        else:
            w.add_outline_item(title=title, page_number=page - 1, parent=parent)
    w.add_metadata({"/Title": TITLE, "/Subject": f"paattu-studio v{version} documentation",
                    "/Creator": "scripts/build_docs_pdf.py (markdown-it-py, mermaid, Microsoft Edge, pypdf)"})
    w.page_mode = "/UseOutlines"
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


# --------------------------------------------------------------------------- checks
def page_texts(pdf: bytes) -> list[str]:
    """The text of every page (PyMuPDF if installed: better with Tamil; else pypdf)."""
    try:
        import warnings  # noqa: PLC0415

        warnings.filterwarnings("ignore", category=FutureWarning)
        import fitz  # noqa: PLC0415

        with fitz.open(stream=pdf, filetype="pdf") as d:
            return [p.get_text() for p in d]
    except ImportError:
        from pypdf import PdfReader  # noqa: PLC0415

        return [p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages]


def find_secrets(text: str) -> list[str]:
    """Strings that look like API keys or tokens (Groq gsk_, Hugging Face hf_, OpenAI-style sk-)."""
    text = re.sub(r"data:[\w/+.-]+;base64,[A-Za-z0-9+/=]+", "", text)  # embedded fonts are not secrets
    out = []
    for pat in SECRET_PATTERNS:
        out += [m.group(0)[:6] + "..." for m in re.finditer(pat, text)]
    return out


def table_split_problems(found: dict[str, int], tables: dict[str, list[str]]) -> list[str]:
    """Tables of <= KEEP_TABLE_ROWS rows on two pages, or a page with fewer than EDGE_ROWS rows of a table."""
    out = []
    for key, ids in tables.items():
        pages = [found.get(i) for i in ids]
        if None in pages:
            out.append(f"{key}: no page found for some rows")
            continue
        per_page: dict[int, int] = {}
        for pg in pages:
            per_page[pg] = per_page.get(pg, 0) + 1
        if len(per_page) == 1:
            continue
        if len(ids) <= KEEP_TABLE_ROWS or min(per_page.values()) < EDGE_ROWS:
            out.append(f"{key} ({len(ids)} rows): rows per page {per_page}")
    return out


def split_words(texts: list[str], tokens: set[str]) -> list[tuple[int, str]]:
    """(page, "prese/t") for known names (fields, commands, options, file names) that the PDF breaks
    over two lines anywhere but right after _ - \\ or /."""
    tokens = {t for t in tokens if len(t) >= 4}
    prefixes = {t[:i] for t in tokens for i in range(1, len(t))}
    out = []
    for pno, text in enumerate(texts, 1):
        lines = [ln.split() for ln in text.splitlines()]
        for i, words in enumerate(lines):
            if not words:
                continue
            parts = [words[-1].lstrip("(`'\"")]
            if parts[0] not in prefixes:
                continue
            for nxt in lines[i + 1:i + 4]:
                if not nxt:
                    break
                parts.append(nxt[0])
                cand = "".join(parts).rstrip(".,;:)`'\"")
                if cand in tokens:
                    if not all(ok_break(a) for a in parts[:-1]):
                        out.append((pno, "/".join(parts)))
                    break
                if cand not in prefixes or len(nxt) > 1:
                    break
    return out


def ok_break(piece: str) -> bool:
    """A line may end inside a name only after _ \\ / or after a "-" that follows a letter or digit."""
    return piece[-1] in "_\\/" or (piece[-1] == "-" and len(piece) > 1 and piece[-2].isalnum())


def known_tokens(chapters: list["Chapter"], help_text: str) -> set[str]:
    """Names that must never be broken mid-word: brief fields, commands, options, and every code
    word inside a table cell."""
    from paattu.brief import Brief  # noqa: PLC0415

    toks = set(Brief.model_fields)
    toks |= set(re.findall(r"--[a-z][a-z0-9-]+", help_text))
    for ch in chapters:
        for tbl in re.findall(r"<table>.*?</table>", ch.html, flags=re.S):
            for code in re.findall(r"<code[^>]*>(.*?)</code>", tbl, flags=re.S):
                plain = html.unescape(re.sub(r"<[^>]+>", "", code))
                toks |= {w.strip(".,;:()`'\"") for w in plain.split()}
    return {t for t in toks if t and not t.isdigit()}


def page_heading(page: int, heading_pages: list[tuple[int, str]]) -> str:
    """The last heading that starts on or before `page`."""
    name = ""
    for pg, text in heading_pages:
        if pg <= page:
            name = text
    return name


def near_empty_pages(texts: list[str], limit: int = NEAR_EMPTY_CHARS) -> list[tuple[int, int]]:
    """(page, characters) of pages with less than `limit` characters of text (spaces not counted)."""
    return [(i, n) for i, t in enumerate(texts, 1) if (n := len("".join(t.split()))) < limit]


def lonely_headings(pdf: bytes, ids: set[str], bottom_pt: float = 105.0) -> list[tuple[str, int]]:
    """Headings that start in the last ~1.5 cm of a page's text area (alone at the bottom)."""
    from pypdf import PdfReader  # noqa: PLC0415

    r = PdfReader(io.BytesIO(pdf))
    out = []
    for name, d in r.named_destinations.items():
        hid = str(name).lstrip("/")
        if hid not in ids:
            continue
        try:
            top = float(d.top) if d.top is not None else None
            page = r.get_destination_page_number(d) + 1
        except Exception:  # noqa: BLE001
            continue
        if top is not None and top < bottom_pt:
            out.append((hid, page))
    return sorted(out, key=lambda x: x[1])


def missing_anchors(html_text: str) -> list[str]:
    ids = set(re.findall(r'\sid="([^"]+)"', html_text))
    hrefs = set(re.findall(r'href="#([^"]+)"', html_text))
    return sorted(h for h in hrefs if h not in ids and not h.startswith("search="))


def run_tests() -> str:
    """Run `python -m pytest` and return e.g. '241 passed'. The build test of this script is skipped
    inside (it would build the guide again) and counted as passed, because this build is that test."""
    env = dict(os.environ, PAATTU_DOCS_BUILDING="1", PYTHONIOENCODING="utf-8")
    # no extra -q: pytest.ini already adds -q, and -qq would hide the summary line
    r = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider"], cwd=ROOT, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
    lines = (r.stdout or "").strip().splitlines()
    summary = next((ln for ln in reversed(lines) if re.search(r"\d+ (passed|failed)", ln)), "")
    if not summary:
        raise SystemExit(f"could not read the result of python -m pytest:\n{r.stdout[-2000:]}")
    counts = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|skipped|errors?|deselected)", summary)}
    if r.returncode != 0 or counts.get("failed") or counts.get("error") or counts.get("errors"):
        raise SystemExit(f"python -m pytest failed, so the guide is not built:\n{r.stdout[-3000:]}")
    own = len(re.findall(r"^def test_build_", (ROOT / "tests" / "test_docs_pdf.py").read_text(encoding="utf-8"), re.M))
    passed = counts.get("passed", 0) + min(own, counts.get("skipped", 0))
    other_skips = counts.get("skipped", 0) - min(own, counts.get("skipped", 0))
    return f"{passed} passed" + (f", {other_skips} skipped" if other_skips else "")


def render_png(pdf_file: Path, pages: list[int], out_dir: Path, zoom: float = 1.6) -> list[Path]:
    """Pages -> PNG files (needs PyMuPDF), to look at Tamil and diagrams by eye."""
    try:
        import warnings  # noqa: PLC0415

        warnings.filterwarnings("ignore", category=FutureWarning)
        import fitz  # noqa: PLC0415
    except ImportError:
        print("note: PyMuPDF not installed, no PNG previews")
        return []
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    with fitz.open(pdf_file) as d:
        for n in pages:
            if 1 <= n <= len(d):
                f = out_dir / f"page_{n:03d}.png"
                d[n - 1].get_pixmap(matrix=fitz.Matrix(zoom, zoom)).save(f)
                files.append(f)
    return files


# --------------------------------------------------------------------------- main
def build(out_dir: Path, browser: str | None = None, pdf: bool = True, tests: bool = True,
          png_dir: Path | None = None) -> dict:
    from paattu import __version__ as version  # noqa: PLC0415

    today = dt.date.today().isoformat()
    commit, dirty = git_info()
    if tests:
        print("running python -m pytest (for the test count in the guide)...")
        PLACEHOLDERS["TEST_COUNT"] = run_tests()
        print(f"tests: {PLACEHOLDERS['TEST_COUNT']}")
    else:
        PLACEHOLDERS.setdefault("TEST_COUNT", "all passed")
    errors: list[str] = []
    for f in [*doc_files(), CHEAT_SHEET]:
        if s := find_secrets(f.read_text(encoding="utf-8")):
            errors.append(f"{f.name}: looks like a secret: {s}")
    if errors:
        raise SystemExit("STOP: " + "; ".join(errors))
    chapters = [convert(p) for p in doc_files()]
    cheat = convert(CHEAT_SHEET) if CHEAT_SHEET.exists() else None
    appendix, app_heads = help_appendix()
    toc_entries = [(1, cheat.prefix, cheat.title)] if cheat else []
    for ch in chapters:
        toc_entries += [(lvl, hid, txt) for lvl, hid, txt in ch.headings if lvl <= 2]
    toc_entries += [(lvl, hid, txt) for lvl, hid, txt in app_heads if lvl == 1]
    toc_entries.append((1, INDEX_ID, "Index"))
    all_chapters = chapters + ([cheat] if cheat else [])
    all_ids = {hid for ch in all_chapters for _, hid, _ in ch.headings} | {hid for _, hid, _ in app_heads}
    all_ids |= {ch.prefix for ch in all_chapters} | {INDEX_ID}
    missing = sorted({h for ch in all_chapters for h in re.findall(r'href="#([^"]+)"', ch.html)} - all_ids)
    if missing:
        raise SystemExit(f"links to headings that do not exist: {missing}")
    fonts = font_face()
    out_dir.mkdir(parents=True, exist_ok=True)
    html_out, pdf_out = out_dir / f"{OUT_NAME}.html", out_dir / f"{OUT_NAME}.pdf"
    mermaid_sources = [m for ch in chapters for m in ch.mermaid]
    terms = index_terms()
    kw = dict(cheat=cheat, commit=commit, dirty=dirty)
    exe = find_browser(browser)
    if exe is None:
        if pdf:
            raise SystemExit("No Microsoft Edge or Chrome found: install one, or pass --edge PATH.")
        html_out.write_text(assemble(chapters, appendix, toc_entries, None, [], version, today, fonts,
                                     index=index_html(None), screen=True, **kw), encoding="utf-8")
        return {"html": html_out}
    br = Browser(exe)
    try:
        svgs = render_mermaid(br, mermaid_sources, fonts)
        sizes = [round(diagram_pt(s), 1) for s in svgs]
        print(f"diagrams: {len(svgs)} drawn with mermaid; smallest text on paper (pt): {sizes}")
        small = [i + 1 for i, s in enumerate(sizes) if s < MIN_DIAGRAM_PT]
        if small:
            errors.append(f"diagram(s) {small} would print with text under {MIN_DIAGRAM_PT} pt: "
                          "make them smaller (split them, or flowchart LR / TD)")
        result = {"html": html_out, "diagrams": len(svgs), "diagram_pt": sizes}
        pages: dict[str, int] = {}
        found_terms: dict[str, list[int]] | None = None
        if pdf:
            src = br.tmp / "guide.html"
            for attempt in range(1, 6):
                src.write_text(assemble(chapters, appendix, toc_entries, pages or {h: 888 for _, h, _ in toc_entries},
                                        svgs, version, today, fonts, index=index_html(found_terms or
                                        {t: [888] for t in terms}), **kw), encoding="utf-8")
                body = br.pdf(src)
                found, n = dest_pages(body)
                texts = page_texts(body)
                new = {h: found[h] for _, h, _ in toc_entries if h in found}
                first = found.get(chapters[0].prefix, 1)
                last = min(found.get(APPENDIX_ID, n + 1), found.get(INDEX_ID, n + 1)) - 1
                new_terms = find_terms(texts, terms, first, last)
                if new == pages and new_terms == found_terms:
                    break
                pages, found_terms = new, new_terms
            lost = [t for _, h, t in toc_entries if h not in pages]
            if lost:
                errors.append(f"no page found for: {lost}")
            starts = sorted([(pages[h], t) for lvl, h, t in toc_entries if lvl == 1 and h in pages]
                            + ([(found["toc"], "Contents")] if "toc" in found else []))
            chapter_of = []
            for i in range(1, n + 1):
                name = ""
                for p, t in starts:
                    if p <= i:
                        name = t
                chapter_of.append(name)
            ov_file = br.tmp / "overlay.html"
            ov_file.write_text(overlay_html(n, chapter_of, fonts, version, landscape_pages(body)), encoding="utf-8")
            overlay = br.pdf(ov_file)
            outline = [(lvl, t, pages[h]) for lvl, h, t in toc_entries if h in pages]
            final_pdf = finish_pdf(body, overlay, outline, version)
            # ---- checks on the finished PDF
            final_texts = page_texts(final_pdf)
            if s := find_secrets("\n".join(final_texts)):
                errors.append(f"the PDF has text that looks like a secret: {s}")
            body_texts = texts
            chapter_starts = {p for p, _ in starts}
            empty = near_empty_pages(body_texts)
            result["near_empty"] = empty
            heading_pages = sorted((found[hid], txt) for ch in all_chapters for _, hid, txt in ch.headings
                                   if hid in found)
            bad_empty = [(p, c, page_heading(p, heading_pages)) for p, c in empty if p != 1]
            if bad_empty:
                errors.append("pages with under %d characters of text: " % NEAR_EMPTY_CHARS
                              + "; ".join(f"page {p} ({c} chars, under '{h}')" for p, c, h in bad_empty))
            tables = {k: v for ch in all_chapters for k, v in table_rows(ch.html).items()}
            if bad_tables := table_split_problems(found, tables):
                errors.append("tables split badly over pages: " + "; ".join(bad_tables))
            result["tables"] = len(tables)
            if split := split_words(texts, known_tokens(all_chapters, html.unescape(appendix))):
                errors.append("names broken in the middle of a word: "
                              + ", ".join(f"page {p}: {w}" for p, w in split))
            if cheat and (found.get(cheat.prefix) != 2 or not texts[2].lstrip().startswith("Contents")):
                errors.append(f"the cheat sheet must be exactly page 2 (it starts on page {found.get(cheat.prefix)}, "
                              "and page 3 must be the contents)")
            if wide := br.wide_tables():
                errors.append(f"tables wider than the page: {wide}")
            heading_ids = {hid for ch in chapters for lvl, hid, _ in ch.headings if lvl >= 2}
            lonely = lonely_headings(body, heading_ids)
            result["lonely_headings"] = lonely
            toc_bad = [h for h in re.findall(r'href="#([^"]+)"', toc_html(toc_entries, pages)) if h not in found]
            if toc_bad:
                errors.append(f"TOC links with no target in the PDF: {toc_bad}")
            pdf_out.write_bytes(final_pdf)
            result.update(pdf=pdf_out, pages=n, toc_passes=attempt, chapter_starts=sorted(chapter_starts),
                          index_terms=len(found_terms or {}))
            print(f"pages: {n}; index: {len(found_terms or {})} terms; TOC passes: {attempt}")
            print("pages with < 300 characters of text: "
                  + (", ".join(f"{p} ({c})" for p, c in empty) or "none") + "  (page 1 is the cover)")
            if lonely:
                print(f"WARNING: headings alone at the bottom of a page: {lonely}")
            if png_dir:
                tamil = next((i for i, t in enumerate(final_texts, 1) if i > 2 and len(re.findall(r"[\u0B80-\u0BFF]", t)) > 150), None)
                diag = sorted({found[f"diagram-{i}"] for i in range(1, len(svgs) + 1) if f"diagram-{i}" in found})
                extra = [found[h] for h in ("d05-every-field", "d04-comparison") if h in found]
                want = sorted({1, 2, *([tamil] if tamil else []), *diag, *extra, *(p for p, *_ in bad_empty)})
                result["png"] = render_png(pdf_out, want, png_dir)
                result.update(tamil_page=tamil, diagram_pages=diag)
                print(f"PNG previews in {png_dir}: pages {want} (Tamil page {tamil}, diagram pages {diag})")
        page_html = assemble(chapters, appendix, toc_entries, pages or None, svgs, version, today, fonts,
                             index=index_html(found_terms), screen=True, **kw)
        if s := find_secrets(page_html):
            errors.append(f"the HTML has text that looks like a secret: {s}")
        if bad := missing_anchors(page_html):
            errors.append(f"HTML links with no target: {bad}")
        if errors:
            raise SystemExit("BUILD FAILED:\n  " + "\n  ".join(errors))
        html_out.write_text(page_html, encoding="utf-8")
        print("checks: links OK, no secrets, diagram text >= 9 pt, no short pages, tables kept together, "
              "no names broken mid-word, cheat sheet = 1 page, tables fit the page")
        return result
    finally:
        br.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, default=DOCS, help="where to write the .pdf and .html (default docs/)")
    ap.add_argument("--edge", help="path to msedge.exe or chrome.exe (default: found automatically)")
    ap.add_argument("--html-only", action="store_true", help="write only the HTML (no PDF)")
    ap.add_argument("--no-tests", action="store_true", help="do not run pytest (the test count says 'all passed')")
    ap.add_argument("--png", type=Path, help="also save some pages as PNG pictures in this folder (needs PyMuPDF)")
    a = ap.parse_args(argv)
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    t0 = time.time()
    r = build(a.out_dir, a.edge, pdf=not a.html_only, tests=not a.no_tests, png_dir=a.png)
    print(f"wrote {r['html']}")
    if r.get("pdf"):
        kb = r["pdf"].stat().st_size / 1024
        print(f"wrote {r['pdf']} ({r['pages']} pages, {kb:.0f} KB) in {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
