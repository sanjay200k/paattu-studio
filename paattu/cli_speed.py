"""Speed commands: the persistent ACE-Step worker (server) and many songs in one go (batch)."""
from __future__ import annotations

import glob
from pathlib import Path

import typer
from rich.markup import escape

from .brief import load_brief
from .cli import _fail, app, console
from .runs import Run, create_run, open_run, quote_path, short_ref

server_app = typer.Typer(help="Keep ACE-Step loaded between jobs (saves the ~7 min model load per run).",
                         no_args_is_help=True)
app.add_typer(server_app, name="server")


def _print_status() -> None:
    from . import server  # noqa: PLC0415

    for line in server.describe():
        console.print(escape(line), soft_wrap=True)


@server_app.command("start")
def server_start(
    wait: bool = typer.Option(False, "--wait", help="Block until the model is loaded (first time ~7 min)"),
    idle_minutes: float = typer.Option(120.0, help="Stop by itself after this many idle minutes (0 = never)"),
) -> None:
    """Start the ACE-Step worker in the background; generate/make/batch then use it automatically."""
    from . import generate as gen  # noqa: PLC0415
    from . import server  # noqa: PLC0415

    if server.is_running():
        console.print("Already running.")
        _print_status()
        return
    ok, why = gen.LocalBackend().available()
    if not ok:
        _fail(why)
    try:
        server.start(idle_minutes=idle_minutes, wait=wait,
                     on_line=lambda s: console.print(s, markup=False, highlight=False, soft_wrap=True)
                     if s.startswith(gen.KEY_LINE_PREFIXES) or "takes generated" in s else None)
    except server.ServerError as e:
        _fail(str(e))
    console.print("[green]Server started.[/]" + ("" if wait else " The model loads with the first job "
                  "(or now with --wait). It keeps ~10 GB of RAM in use while running."))
    _print_status()


@server_app.command("stop")
def server_stop(force: bool = typer.Option(False, "--force", help="Kill it now, even mid-take")) -> None:
    """Stop the worker (after the current take) and free its RAM and VRAM."""
    from . import server  # noqa: PLC0415

    if not server.is_running() and not force:
        console.print("Server is not running.")
        return
    if server.stop(force=force):
        console.print("[green]Server stopped.[/]")
    else:
        _fail("the server is still busy with a take; wait, or use: python -m paattu server stop --force")


@server_app.command("status")
def server_status() -> None:
    """Show whether the worker runs, which model it holds, its queue and heartbeat."""
    _print_status()


# --------------------------------------------------------------------------- batch
def expand_inputs(patterns: list[str]) -> list[str]:
    """Globs are expanded here (PowerShell passes briefs\\*.yaml through literally). A pattern that
    matches no file and has no wildcard is kept: it may be a run id."""
    out: list[str] = []
    for p in patterns:
        if any(ch in p for ch in "*?["):
            hits = sorted(glob.glob(p))
            if not hits:
                console.print(f"[yellow]no files match {escape(p)}[/]")
            out += hits
        else:
            out.append(p)
    return list(dict.fromkeys(out))


def _open_or_create(item: str) -> Run:
    path = Path(item)
    if path.suffix.lower() in (".yaml", ".yml") and path.is_file():
        return create_run(load_brief(path), path)
    return open_run(item)


def _best(rows: list[dict]) -> dict:
    return rows[0] if rows else {}


@app.command()
def batch(
    inputs: list[str] = typer.Argument(..., help="Brief YAML files or globs (briefs\\*.yaml), or run ids to continue"),
    takes: int = typer.Option(2, min=1, max=8, help="Takes per song"),
    backend: str = typer.Option("auto", help="Music backend: auto (= MUSIC_BACKEND, default local) | local | hf_space | colab"),
    lyrics_backend: str = typer.Option("auto", help="auto|gemini|groq|ollama|manual"),
    bpm: int = typer.Option(None, min=40, max=220, help="Tempo for every song (overrides briefs and presets)"),
    clarity: bool = typer.Option(False, "--clarity", help="Clearer words: 10% slower + diction tags in the caption"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Approve lyrics without asking (QA errors still stop that song)"),
    override_qa: bool = typer.Option(False, "--override-qa", help="Continue even if lyrics QA has errors"),
    keep_server: bool = typer.Option(False, "--keep-server", help="Leave the worker running if batch started it"),
) -> None:
    """Many songs: 1) lyrics + approval for every brief now, 2) unattended generation, 3) scoring + summary."""
    from rich.table import Table  # noqa: PLC0415

    from . import generate as gen  # noqa: PLC0415
    from . import server  # noqa: PLC0415
    from .cli_pipeline import (approve_lyrics, cmd_for, do_generate, do_score, eta_line,  # noqa: PLC0415
                               write_lyrics_into)

    items = expand_inputs(inputs)
    if not items:
        _fail("nothing to do: no brief files or runs given")
    status: dict[str, str] = {}
    runs: list[Run] = []

    console.rule(f"1/3 lyrics + approval ({len(items)} song{'s' if len(items) != 1 else ''})")
    for item in items:
        try:
            run = _open_or_create(item)
        except Exception as e:  # noqa: BLE001
            console.print(f"[red]skip {escape(item)}:[/] {escape(str(e))}")
            status[item] = f"skipped: {e}"
            continue
        console.print(f"\n[bold]{escape(run.name)}[/] (id {short_ref(run)}) from {escape(item)}")
        try:
            b = run.brief()
            done = run.completed_stages()
            if not b.instrumental:
                if "lyrics" not in done:
                    write_lyrics_into(run, b, lyrics_backend)
                if "generate" not in done:
                    approve_lyrics(run, b, ask=not yes, interactive=not yes, override_qa=override_qa)
            else:
                run.mark_stage("lyrics")
                run.mark_stage("approved")
            runs.append(run)
            status[run.name] = "approved"
        except (typer.Exit, SystemExit, Exception) as e:  # noqa: BLE001
            status[run.name] = f"stopped at lyrics ({type(e).__name__})"
            console.print(f"[yellow]{escape(run.name)}: not generated[/] (resume later: python -m paattu resume {short_ref(run)})")

    if not runs:
        _fail("no song was approved")

    console.rule(f"2/3 generation ({len(runs)} songs x {takes} takes, unattended)")
    try:
        bname = gen.get_backend(backend).name
    except gen.GenerationError as e:
        _fail(str(e))
    started_server = False
    if bname == "local" and not server.is_running():
        try:
            server.start()
            started_server = True
            console.print("Started the ACE-Step worker: the model loads once for the whole batch.")
        except server.ServerError as e:
            console.print(f"[yellow]could not start the server ({escape(str(e))}); each song loads the model itself[/]")
    if bname == "local":
        n_total = sum(takes for r in runs if "generate" not in r.completed_stages())
        dur = max((r.brief().target_seconds for r in runs), default=60)
        console.print(eta_line({"duration": dur, "model": gen.DEFAULT_MODEL["local"], "inference_steps": 8}, n_total)
                      + " (whole batch, longest song length)", soft_wrap=True)
    generated: list[Run] = []
    try:
        for i, run in enumerate(runs, 1):
            console.print(f"\n[bold]{i}/{len(runs)} {escape(run.name)}[/]")
            done = run.completed_stages()
            if "generate" in done:
                generated.append(run)
                status[run.name] = "generated earlier"
                continue
            try:
                if run.takes() and run.missing_takes():
                    do_generate(run.path, backend=backend, only_missing=True)
                else:
                    do_generate(run.path, takes, backend, approved=True, bpm=bpm, clarity=clarity,
                                override_qa=override_qa)
                generated.append(run)
                status[run.name] = "generated"
            except typer.Exit as e:
                if bname == "colab" and getattr(e, "exit_code", 1) == 0:
                    status[run.name] = "job.json exported for Colab"
                else:
                    status[run.name] = "generation failed or partial (resume it later)"
            except Exception as e:  # noqa: BLE001 - one song must not stop the batch
                status[run.name] = f"generation failed: {e}"
                console.print(f"[red]{escape(run.name)} failed:[/] {escape(str(e))}")
    finally:
        if started_server and not keep_server:
            server.stop()
            console.print("Stopped the ACE-Step worker (memory freed).")

    console.rule("3/3 scoring")
    rows_by: dict[str, list[dict]] = {}
    for run in generated:
        try:
            _, rows = do_score(run.path)
            rows_by[run.name] = rows
            status[run.name] = "scored"
        except (typer.Exit, SystemExit, Exception) as e:  # noqa: BLE001
            status[run.name] = f"scoring failed ({type(e).__name__})"

    t = Table(title="batch summary")
    for c in ("run", "id", "status", "best", "recall strict", "lenient", "bar", "next"):
        t.add_column(c, overflow="fold")
    for run in runs:
        rows = rows_by.get(run.name, [])
        best = _best(rows)
        v = run.flag("verdict") or {}
        bar = "-" if not v else ("[green]PASS[/]" if v.get("pass") else
                                 "[red]FAIL[/]" + (" (lenient: pass)" if v.get("lenient_would_pass") else ""))
        nxt = cmd_for(run, "listen") if rows and not run.brief().instrumental else (
            cmd_for(run, "pick", f" {int(best['take'].split('_')[-1])}") if rows else f"python -m paattu resume {short_ref(run)}")
        t.add_row(run.name, short_ref(run), status.get(run.name, "?"), best.get("take", "-"),
                  "-" if best.get("recall") is None else f"{best['recall']:.0%}",
                  "-" if best.get("recall_lenient") is None else f"{best['recall_lenient']:.0%}", bar, escape(nxt))
    console.print(t)
    for item, st in status.items():
        if st.startswith("skipped"):
            console.print(f"[yellow]{escape(item)}: {escape(st)}[/]")
    console.print(f"Run folders are in {escape(quote_path(runs[0].path.parent))}", soft_wrap=True)
