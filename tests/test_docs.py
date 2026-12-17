"""docs/03_COMMANDS.md's option reference is generated from --help and must stay in sync."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_gen():
    spec = importlib.util.spec_from_file_location("gen_command_docs", ROOT / "scripts" / "gen_command_docs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_command_docs_match_help():
    gen = load_gen()
    doc = gen.DOC.read_text(encoding="utf-8")
    assert gen.render(doc) == doc, "run: python scripts/gen_command_docs.py"


def test_every_command_documented():
    gen = load_gen()
    doc = gen.DOC.read_text(encoding="utf-8")
    names = [" ".join(a) for a in gen.command_names()]
    assert {"listen", "batch", "server start", "server stop", "server status"} <= set(names)
    for n in names:
        assert f"<!-- help:{n} -->" in doc
        top = n.split()[0]
        assert f"## {top}" in doc, f"docs/03 has no hand-written section for {top}"
