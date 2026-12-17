"""Regenerate the "Option reference" in docs/03_COMMANDS.md from the real --help output.

    python scripts/gen_command_docs.py          # rewrite docs/03_COMMANDS.md
    python scripts/gen_command_docs.py --check  # exit 1 if the docs are out of date (used by a test)

Each command's help lives between <!-- help:NAME --> and <!-- /help:NAME --> markers inside the
"## Option reference" section at the end of the file; the section is (re)built from scratch.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DOC = ROOT / "docs" / "03_COMMANDS.md"
HEADING = "## Option reference (generated from --help)"
WIDTH = "100"


def command_names() -> list[list[str]]:
    import typer  # noqa: PLC0415

    from paattu.cli import app  # noqa: PLC0415

    group = typer.main.get_command(app)
    out: list[list[str]] = []
    for name in sorted(group.commands):
        cmd = group.commands[name]
        sub = getattr(cmd, "commands", None)
        if sub:
            out += [[name, s] for s in sorted(sub)]
        else:
            out.append([name])
    return out


def help_text(args: list[str]) -> str:
    from typer.testing import CliRunner  # noqa: PLC0415

    from paattu.cli import app  # noqa: PLC0415

    env = {"COLUMNS": WIDTH, "NO_COLOR": "1", "TERM": "dumb", "_TYPER_FORCE_DISABLE_TERMINAL": "1"}
    r = CliRunner().invoke(app, [*args, "--help"], env=env, prog_name="python -m paattu")
    if r.exit_code != 0:
        raise SystemExit(f"--help failed for {' '.join(args)}: {r.output}")
    text = re.sub(r"\x1b\[[0-9;]*m", "", r.output)
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def build_section() -> str:
    parts = [HEADING, "",
             "This part is written by `python scripts/gen_command_docs.py` from the program itself, so it is always",
             "exact. Do not edit it by hand: change the help text in the code and run the script again.", ""]
    for args in command_names():
        name = " ".join(args)
        parts += [f"### {name}", "", f"<!-- help:{name} -->", "```text", help_text(args), "```",
                  f"<!-- /help:{name} -->", ""]
    return "\n".join(parts).rstrip() + "\n"


def render(doc: str) -> str:
    head = doc.split(HEADING)[0].rstrip() + "\n\n"
    return head + build_section()


def main(argv: list[str]) -> int:
    os.environ.setdefault("COLUMNS", WIDTH)
    doc = DOC.read_text(encoding="utf-8")
    new = render(doc)
    if "--check" in argv:
        if new != doc:
            print(f"{DOC.name} is out of date: run python scripts/gen_command_docs.py")
            return 1
        print(f"{DOC.name} is up to date")
        return 0
    DOC.write_text(new, encoding="utf-8", newline="\n")
    print(f"wrote {DOC} ({len(command_names())} commands)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
