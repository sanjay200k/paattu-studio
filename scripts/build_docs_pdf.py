"""Build the complete guide: docs/paattu-studio-guide.pdf and docs/paattu-studio-guide.html.

    python scripts\\build_docs_pdf.py                  # writes both files into docs\\
    python scripts\\build_docs_pdf.py --out-dir C:\\tmp  # somewhere else (used by the test)
    python scripts\\build_docs_pdf.py --edge "C:\\...\\chrome.exe"   # another Chromium browser

How it works (free tools only):
1. docs/00..11 Markdown -> HTML with markdown-it-py (tables, fenced code with Pygments colours).
   Links between the docs become links inside the one file. The generated option reference at the
   end of docs/03 moves to Appendix A, which holds the real `--help` of every command.
2. Mermaid diagrams are drawn to SVG by mermaid.js (scripts/vendor/mermaid.min.js, MIT) inside a
   headless Microsoft Edge (or Chrome), controlled over the DevTools protocol.
3. Edge prints the HTML to an A4 PDF. The table of contents gets its page numbers from a first
   print (from the PDF's link targets), then the PDF is printed again.
4. pypdf adds the running header / footer (guide title, chapter, page X of Y) and PDF bookmarks.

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
HELP_WIDTH = "88"  # columns of the --help boxes in the appendix (fits A4 at 8.5 pt)
OPTION_REF_HEADING = "## Option reference (generated from --help)"
APPENDIX_ID = "appendix-help"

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
    return sorted(DOCS.glob("[0-9][0-9]_*.md"))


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
    return f'<pre class="code hl"><code>{body.rstrip()}</code></pre>'


def _markdown():
    from markdown_it import MarkdownIt  # noqa: PLC0415

    md = MarkdownIt("commonmark", {"html": True, "highlight": _highlight}).enable("table").enable("strikethrough")

    def code_inline(_self, tokens, idx, _options, _env):
        # allow line breaks after path separators etc., so long names wrap without splitting plain words
        text = html.escape(tokens[idx].content)
        if len(text) > 12:
            text = re.sub(r"([\\/._=,|-]+)", r"\1<wbr>", text)
        return f"<code>{text}</code>"

    md.add_render_rule("code_inline", code_inline)
    return md


def _plain(inline_token) -> str:
    return "".join(c.content for c in (inline_token.children or []) if c.type in ("text", "code_inline"))


def rewrite_href(href: str, prefix: str, ids: set[str] | None = None) -> str:
    """Links between the docs become anchors inside the one guide."""
    if re.match(r"^[a-z]+:", href):
        return href
    m = re.match(r"^(?:\./)?(\d\d_[^#/]+\.md)?(?:#(.*))?$", href)
    if not m:
        return href
    file, frag = m.group(1), m.group(2)
    target = prefix_of(file) if file else prefix
    if frag == "option-reference-generated-from---help":
        return f"#{APPENDIX_ID}"
    return f"#{target}-{frag}" if frag else f"#{target}"


def convert(path: Path) -> Chapter:
    ch = Chapter(path, prefix_of(path.name))
    text = path.read_text(encoding="utf-8")
    if path.name.startswith("03_") and OPTION_REF_HEADING in text:
        text = text.split(OPTION_REF_HEADING)[0].rstrip() + (
            "\n\n## Option reference\n\nThe exact `--help` output of every command is in "
            f"[Appendix A](#option-reference-generated-from---help) at the end of this guide.\n")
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
    ch.html = body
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
h1, h2, h3, h4 { line-height: 1.25; break-after: avoid; page-break-after: avoid; }
h1 { font-size: 21pt; margin: 0 0 12pt; padding-bottom: 6pt; border-bottom: 2px solid var(--accent); color: var(--accent); }
h2 { font-size: 15pt; margin: 18pt 0 6pt; padding-bottom: 2pt; border-bottom: 1px solid var(--line); }
h3 { font-size: 12.5pt; margin: 14pt 0 4pt; }
h4 { font-size: 11pt; margin: 12pt 0 4pt; }
h2 code, h3 code { font-size: 0.9em; }
p, li { orphans: 3; widows: 3; }
a { color: var(--accent); text-decoration: none; }
a.ext { text-decoration: underline; text-decoration-color: #9fbbe0; overflow-wrap: anywhere; }
code { font-family: "TamilNoto", Consolas, "Cascadia Mono", "Courier New", monospace; font-size: 9.3pt;
       background: var(--code); padding: 0 2px; border-radius: 3px; overflow-wrap: anywhere; }
pre { font-family: "TamilNoto", Consolas, "Cascadia Mono", "Courier New", monospace; font-size: 8.6pt;
      line-height: 1.35; background: var(--code); border: 1px solid #e1e5ea; border-radius: 4px;
      padding: 6pt 8pt; white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; }
pre code { background: none; padding: 0; font-size: inherit; }
pre.help { font-size: 8.4pt; line-height: 1.25; }
blockquote { margin: 8pt 0; padding: 4pt 10pt; border-left: 3px solid var(--accent); background: #f3f7fc; color: #24303d; }
.tbl { width: 100%; }
table { width: 100%; border-collapse: collapse; margin: 6pt 0 10pt; font-size: 9.6pt; line-height: 1.35; }
thead { display: table-header-group; }
th, td { border: 1px solid var(--line); padding: 3pt 5pt; vertical-align: top; text-align: left;
         overflow-wrap: break-word; word-break: normal; hyphens: manual; }
th { background: #eef2f6; }
tr { break-inside: avoid; page-break-inside: avoid; }
td code, th code { font-size: 8.8pt; overflow-wrap: break-word; }
li.task { list-style: none; margin-left: -1.2em; }
hr { border: none; border-top: 1px solid var(--line); margin: 14pt 0; }
.diagram { text-align: center; margin: 8pt 0 12pt; break-inside: avoid; page-break-inside: avoid; }
.diagram svg { max-width: 100% !important; max-height: 225mm; height: auto; }
/* a wide diagram gets its own landscape page, so its labels stay readable */
@page wide { size: A4 landscape; margin: 22mm 17mm 20mm 17mm; }
.diagram.wide { page: wide; break-before: page; break-after: page; margin: 0; }
.diagram.wide svg { max-height: 160mm; width: 100%; }
.diagram .cap { font-weight: 700; margin: 0 0 6pt; text-align: left; }
@media screen { .diagram.wide svg { max-height: none; } .print-only { display: none; } }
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
/* table of contents */
.toc h1 { margin-bottom: 8pt; }
.toc ol { list-style: none; margin: 0; padding: 0; }
.toc li { margin: 0; }
.toc a { display: flex; align-items: baseline; color: var(--ink); }
.toc .t { flex: 0 1 auto; }
.toc .dots { flex: 1 1 auto; border-bottom: 1px dotted #9aa4ae; margin: 0 4pt; transform: translateY(-3pt); min-width: 12pt; }
.toc .pn { flex: 0 0 auto; min-width: 18pt; text-align: right; font-variant-numeric: tabular-nums; }
.toc li.l1 { margin-top: 6pt; font-weight: 700; font-size: 11pt; }
.toc li.l2 { padding-left: 16pt; font-size: 9.6pt; line-height: 1.38; }
@media screen {
  body { max-width: 980px; margin: 0 auto; padding: 0 24px 80px; background: #fff; }
  section.chapter { border-top: 3px solid var(--line); margin-top: 48px; padding-top: 16px; }
  .cover { height: auto; padding: 60px 0 30px; }
  .toc .pn, .toc .dots { display: none; }
  .toc a:hover .t { text-decoration: underline; }
}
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


def cover_html(version: str, today: str) -> str:
    return f"""<section class="cover" id="cover">
<p class="t1">{html.escape(TITLE)}</p>
<p class="t2">{html.escape(DESCRIPTION)}</p>
<p class="ta">பாட்டு (paattu) = song</p>
<div class="meta">
<div><b>Version:</b> v{version}</div>
<div><b>Date:</b> {today}</div>
<div><b>Contents:</b> docs 00 to 11, and Appendix A (--help of every command)</div>
</div>
<p class="small">Built from the Markdown files in <code>docs\\</code> by <code>python scripts\\build_docs_pdf.py</code>.
The Markdown files are the source: edit them, then build this guide again.</p>
</section>"""


def assemble(chapters: list[Chapter], appendix: str, toc_entries, pages, svgs: list[str], version: str,
             today: str, fonts: str) -> str:
    it = iter(svgs)

    def put_svg(_m):
        svg = next(it)
        box = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg)
        wide = box and float(box.group(1)) > 1.6 * float(box.group(2))
        if not wide:
            return f'<div class="diagram">{svg}</div>'
        heads = re.findall(r"<h[2-4][^>]*>(.*?)</h[2-4]>", _m.string[:_m.start()], flags=re.S)
        cap = re.sub(r"<[^>]+>", "", heads[-1]) if heads else "Diagram"
        return (f'<p class="print-only">The diagram is on the next page (a wide landscape page).</p>'
                f'<div class="diagram wide"><p class="cap">{cap}</p>{svg}</div>')

    body = [cover_html(version, today), toc_html(toc_entries, pages)]
    for ch in chapters:
        h = re.sub(r'<pre class="mermaid-src">.*?</pre>', put_svg, ch.html, flags=re.S) if svgs else ch.html
        body.append(f'<section class="chapter" id="sec-{ch.prefix}">{h}</section>')
    body.append(f'<section class="chapter">{appendix}</section>')
    return (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">\n<title>{html.escape(TITLE)}</title>\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<style>\n{fonts}\n{CSS}\n{pygments_css()}\n</style></head>\n<body>\n" + "\n".join(body) + "\n</body></html>\n")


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
        flowchart: {htmlLabels: false, useMaxWidth: true, curve: 'basis'}});
      const out = [];
      for (let i = 0; i < codes.length; i++) {
        const r = await mermaid.render('diagram' + i, codes[i]);
        out.push(r.svg);
      }
      return out;
    })(%s)""" % json.dumps(sources)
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


# --------------------------------------------------------------------------- main
def build(out_dir: Path, browser: str | None = None, pdf: bool = True) -> dict:
    from paattu import __version__ as version  # noqa: PLC0415

    today = dt.date.today().isoformat()
    chapters = [convert(p) for p in doc_files()]
    appendix, app_heads = help_appendix()
    toc_entries = []
    for ch in chapters:
        toc_entries += [(lvl, hid, txt) for lvl, hid, txt in ch.headings if lvl <= 2]
    toc_entries += [(lvl, hid, txt) for lvl, hid, txt in app_heads if lvl == 1]
    all_ids = {hid for ch in chapters for _, hid, _ in ch.headings} | {hid for _, hid, _ in app_heads}
    all_ids |= {ch.prefix for ch in chapters}
    missing = sorted({h for ch in chapters for h in re.findall(r'href="#([^"]+)"', ch.html)} - all_ids)
    if missing:
        print(f"WARNING: links to missing headings: {missing}")
    fonts = font_face()
    out_dir.mkdir(parents=True, exist_ok=True)
    html_out, pdf_out = out_dir / f"{OUT_NAME}.html", out_dir / f"{OUT_NAME}.pdf"
    mermaid_sources = [m for ch in chapters for m in ch.mermaid]
    exe = find_browser(browser)
    if exe is None:
        if pdf:
            raise SystemExit("No Microsoft Edge or Chrome found: install one, or pass --edge PATH.")
        html_out.write_text(assemble(chapters, appendix, toc_entries, None, [], version, today, fonts), encoding="utf-8")
        return {"html": html_out}
    br = Browser(exe)
    try:
        svgs = render_mermaid(br, mermaid_sources, fonts)
        print(f"diagrams: {len(svgs)} drawn with mermaid")
        result = {"html": html_out, "diagrams": len(svgs)}
        pages: dict[str, int] = {}
        if pdf:
            src = br.tmp / "guide.html"
            for attempt in range(1, 4):
                src.write_text(assemble(chapters, appendix, toc_entries, pages or {h: 888 for _, h, _ in toc_entries},
                                        svgs, version, today, fonts), encoding="utf-8")
                body = br.pdf(src)
                found, n = dest_pages(body)
                new = {h: found[h] for _, h, _ in toc_entries if h in found}
                if new == pages:
                    break
                pages = new
            lost = [t for _, h, t in toc_entries if h not in pages]
            if lost:
                print(f"WARNING: no page found for: {lost}")
            starts = sorted((pages[h], t) for lvl, h, t in toc_entries if lvl == 1 and h in pages)
            toc_page = found.get("toc", 2)
            chapter_of = []
            for i in range(1, n + 1):
                name = "Contents" if i >= toc_page else ""
                for p, t in starts:
                    if p <= i:
                        name = t
                chapter_of.append(name)
            ov_file = br.tmp / "overlay.html"
            ov_file.write_text(overlay_html(n, chapter_of, fonts, version, landscape_pages(body)), encoding="utf-8")
            overlay = br.pdf(ov_file)
            outline = [(lvl, t, pages[h]) for lvl, h, t in toc_entries if h in pages]
            pdf_out.write_bytes(finish_pdf(body, overlay, outline, version))
            result.update(pdf=pdf_out, pages=n, toc_passes=attempt)
        html_out.write_text(assemble(chapters, appendix, toc_entries, pages or None, svgs, version, today, fonts),
                            encoding="utf-8")
        return result
    finally:
        br.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, default=DOCS, help="where to write the .pdf and .html (default docs/)")
    ap.add_argument("--edge", help="path to msedge.exe or chrome.exe (default: found automatically)")
    ap.add_argument("--html-only", action="store_true", help="write only the HTML (no PDF)")
    a = ap.parse_args(argv)
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    t0 = time.time()
    r = build(a.out_dir, a.edge, pdf=not a.html_only)
    print(f"wrote {r['html']}")
    if r.get("pdf"):
        kb = r["pdf"].stat().st_size / 1024
        print(f"wrote {r['pdf']} ({r['pages']} pages, {kb:.0f} KB) in {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
