"""The docs must match the program: every documented command and option exists, every file path
named in the docs exists, and every link between the docs (and to a heading) works."""
import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
GENERATED = "## Option reference (generated from --help)"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def doc_texts() -> dict[str, str]:
    """docs/*.md, without the generated --help part of 03 (it is checked by test_docs.py)."""
    out = {}
    for p in sorted(DOCS.glob("*.md")):
        if p.name == "README.md":
            continue  # docs/README.md describes the folder (it links the built guide, which is not Markdown)
        out[p.name] = p.read_text(encoding="utf-8").split(GENERATED)[0]
    return out


def cli_options() -> dict[str, set[str]]:
    """'make' -> {'--takes', '--clarity', ...}; 'server start' -> {...}; 'server' -> all of its subcommands."""
    import typer

    from paattu.cli import app

    group = typer.main.get_command(app)
    out: dict[str, set[str]] = {"": {"--help", "--version", "--install-completion", "--show-completion"}}
    for p in group.params:
        out[""] |= set(p.opts) | set(getattr(p, "secondary_opts", []))

    def opts(cmd) -> set[str]:
        s = {"--help"}
        for p in cmd.params:
            s |= {o for o in [*p.opts, *getattr(p, "secondary_opts", [])] if o.startswith("-")}
        return s

    for name, cmd in group.commands.items():
        sub = getattr(cmd, "commands", None)
        if sub:
            out[name] = {"--help"}
            for sname, scmd in sub.items():
                out[f"{name} {sname}"] = opts(scmd)
                out[name] |= out[f"{name} {sname}"]
        else:
            out[name] = opts(cmd)
    return out


HYPOTHETICAL = {"takes"}  # 07_CODE_GUIDE.md shows how to add this example command; it does not exist
CMD_RE = re.compile(r"python -m paattu((?:[ \t]+[^\s`|#\"']+|[ \t]+\"[^\"]*\")*)")


def documented_calls():
    """(doc, command, options) for every `python -m paattu ...` written in the docs."""
    for name, text in doc_texts().items():
        for m in CMD_RE.finditer(text):
            words = m.group(1).split()
            if "python" in words:  # "Next: python -m paattu a 1  or  python -m paattu b 1"
                words = words[:words.index("python")]
            if not words or not re.fullmatch(r"[a-z][a-z-]*", words[0]):
                continue  # `python -m paattu <command>`, `python -m paattu ...`
            cmd = words[0]
            if name == "07_CODE_GUIDE.md" and cmd in HYPOTHETICAL:
                continue
            if cmd == "server" and len(words) > 1 and re.fullmatch(r"[a-z]+", words[1]):
                cmd = f"server {words[1]}"
            opts = [w.split("=")[0] for w in words[1:] if w.startswith("-") and len(w) > 1]
            yield name, cmd, opts


def test_documented_commands_and_options_exist():
    known = cli_options()
    bad = []
    for doc, cmd, opts in documented_calls():
        if cmd not in known:
            bad.append(f"{doc}: unknown command 'python -m paattu {cmd}'")
            continue
        bad += [f"{doc}: 'python -m paattu {cmd}' has no option {o}" for o in opts if o not in known[cmd]]
    assert not bad, "\n".join(sorted(set(bad)))


def test_option_tables_in_03_match_the_commands():
    """Each `## <command>` section of docs/03 may only name options of that command."""
    known = cli_options()
    text = doc_texts()["03_COMMANDS.md"]
    bad = []
    for sec in re.split(r"^## ", text, flags=re.M)[1:]:
        cmd = sec.split("\n", 1)[0].strip()
        if cmd not in known:
            continue
        for line in sec.splitlines():
            if "python -m paattu" in line or "has no" in line or re.search(r"as in `[a-z-]+`", line):
                continue  # whole command lines are checked above; "make has no --model" is fine
            for o in re.findall(r"`(--?[a-z][a-z-]*)", line):
                if o not in known[cmd] and o not in known[""]:
                    bad.append(f"## {cmd}: {o}")
    assert not bad, "options named in docs/03 that the command does not have:\n" + "\n".join(sorted(set(bad)))


def test_the_checker_finds_a_wrong_option():
    known = cli_options()
    assert "--clarity" in known["make"] and "--wait" in known["server start"]
    assert "--no-such-option" not in known["make"]


PATH_RE = re.compile(r"`((?:paattu|scripts|tests|notebooks|data|briefs|docs|assets)[\\/][\w\\/.-]+\.\w+)`")


def test_documented_files_exist():
    missing = []
    for doc, text in doc_texts().items():
        for m in PATH_RE.finditer(text):
            rel = m.group(1).replace("\\", "/")
            if not (ROOT / rel).exists():
                missing.append(f"{doc}: {m.group(1)}")
    assert not missing, "files named in the docs that do not exist:\n" + "\n".join(sorted(set(missing)))


@pytest.fixture(scope="module")
def builder():
    return _load("build_docs_pdf_links", ROOT / "scripts" / "build_docs_pdf.py")


def heading_slugs(builder, path: Path) -> set[str]:
    builder.PLACEHOLDERS.setdefault("TEST_COUNT", "x")
    ch = builder.convert(path)
    return {hid[len(ch.prefix) + 1:] for _, hid, _ in ch.headings if hid != ch.prefix}


def test_links_between_docs_work(builder):
    files = {p.name: p for p in DOCS.glob("*.md") if p.name != "README.md"}
    slugs = {name: heading_slugs(builder, p) for name, p in files.items()}
    bad = []
    for name, text in doc_texts().items():
        text = re.sub(r"```.*?```", "", text, flags=re.S)  # links inside code are not links
        for target in re.findall(r"\]\(([^)\s]+)\)", text):
            if re.match(r"^[a-z]+:", target):
                continue
            file, _, frag = target.partition("#")
            file = file.lstrip("./") or name
            if file not in files:
                bad.append(f"{name}: link to missing file {target}")
            elif frag and frag not in slugs[file] and frag != "option-reference-generated-from---help":
                bad.append(f"{name}: link to missing heading {target}")
    assert not bad, "\n".join(bad)


def test_docs_name_the_current_version():
    """A version number written next to the word "version" in the docs is the program's version."""
    from paattu import __version__

    wrong = []
    for f in sorted((ROOT / "docs").glob("*.md")):
        for m in re.finditer(r"[Vv]ersion\b[^\n]{0,40}?\b(\d+\.\d+\.\d+)\b", f.read_text(encoding="utf-8")):
            if m.group(1) != __version__ and not m.group(1).startswith("1.5"):  # ACE-Step 1.5.x
                wrong.append(f"{f.name}: {m.group(0)}")
    assert not wrong, wrong
