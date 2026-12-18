"""Pipeline commands (lyrics, generate, score, pick, make, space-info)."""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

import typer
from rich.markup import escape

from .brief import load_brief
from .cli import _fail, app, console
from .cli import ask as ask_user
from .runs import Run, create_run, open_run, quote_path, short_ref


def _open_in_editor(path: Path) -> None:
    try:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            import subprocess  # noqa: PLC0415

            subprocess.Popen(["xdg-open" if sys.platform.startswith("linux") else "open", str(path)])
    except Exception as e:
        console.print(f"[yellow]Could not open editor ({e}); edit {path} manually.[/]")


_BIG_DIGITS = {
    "0": ["###", "# #", "# #", "# #", "###"], "1": [" # ", "## ", " # ", " # ", "###"],
    "2": ["###", "  #", "###", "#  ", "###"], "3": ["###", "  #", "###", "  #", "###"],
    "4": ["# #", "# #", "###", "  #", "  #"], "5": ["###", "#  ", "###", "  #", "###"],
    "6": ["###", "#  ", "###", "# #", "###"], "7": ["###", "  #", "  #", "  #", "  #"],
    "8": ["###", "# #", "###", "# #", "###"], "9": ["###", "# #", "###", "  #", "###"],
}


def big_text(text: str) -> str:
    """Digits drawn 5 lines high (other text is returned as it is)."""
    if not text or not all(c in _BIG_DIGITS for c in text):
        return text
    return "\n".join("  ".join(_BIG_DIGITS[c][row].replace("#", "█") for c in text) for row in range(5))


def show_run_id(run_dir: Path) -> None:
    """The short run id in big letters, so the right run's files are opened."""
    from rich.panel import Panel  # noqa: PLC0415

    ref = short_ref(Run(run_dir)) if (run_dir / "brief.yaml").exists() else run_dir.name
    if not ref.isdigit():
        ref = run_dir.name
    console.print(Panel(f"[bold cyan]{escape(big_text(ref))}[/]", title="THIS RUN", expand=False))
    console.print(f"Run folder: [bold]{escape(run_dir.name)}[/]\n"
                  f"Only use files from the folder whose name has [bold]{escape(ref)}[/] in it.", soft_wrap=True)


def _wait_for_paste(prompt_path: Path, response_path: Path, open_editor: bool = True) -> None:
    from .lyrics import has_content, manual_reason, pasted_junk  # noqa: PLC0415

    run_dir = response_path.parent
    direct = [run_dir / "lyrics.ta.txt", run_dir / "lyrics.tanglish.txt"]
    first = response_path.read_text(encoding="utf-8")
    if has_content(first) and not pasted_junk(first):
        return  # already pasted (e.g. on resume)
    console.print(f"\n[bold]{escape(manual_reason())}[/]")
    show_run_id(run_dir)
    console.print(
        f"1. Open [cyan]{escape(quote_path(prompt_path))}[/] and paste it into any free chatbot.\n"
        f"2. Paste ONLY the chatbot's reply into [cyan]{escape(quote_path(response_path))}[/] below the # lines "
        "and save (Ctrl+S).\n"
        "   Accepted: JSON {\"tamil\", \"tanglish\"}, Tamil + '=== TANGLISH ===' + Tanglish, or only one script.\n"
        "   Never paste the prompt itself or lines copied from this terminal.\n"
        f"   Or write the lyrics straight into {direct[0].name} / {direct[1].name} in the run folder.\n",
        soft_wrap=True,
    )
    if open_editor:
        console.print("Opening prompt.txt and response.txt of THIS run in your default editor...")
        _open_in_editor(prompt_path)
        _open_in_editor(response_path)
    while True:
        typer.prompt("Press the Enter key when response.txt (or a lyrics file) is saved", default="",
                     show_default=False)
        text = response_path.read_text(encoding="utf-8")
        if has_content(text):
            junk = pasted_junk(text)
            if not junk:
                return
            console.print(f"[red]Not accepted:[/] {escape(junk)}")
            show_run_id(run_dir)
            continue
        if any(f.exists() and f.read_text(encoding="utf-8").strip() for f in direct):
            return
        console.print("[yellow]response.txt has no lyrics yet (only # comment lines). "
                      "Did you save it (Ctrl+S)? Is it the response.txt of THIS run?[/]")
        show_run_id(run_dir)


def resume_cmd(run: Run, extra: str = "") -> str:
    return f"python -m paattu resume {short_ref(run)}{extra}"


def cmd_for(run: Run, command: str, extra: str = "") -> str:
    """A copy-pasteable command for RUN using its short unique id (e.g. 123731)."""
    return f"python -m paattu {command} {short_ref(run)}{extra}"


def print_next(*cmds: str) -> None:
    console.print("\nNext: " + "  or  ".join(f"[bold]{escape(c)}[/]" for c in cmds), soft_wrap=True)


def print_resume_hint(run: Run, extra: str = "") -> None:
    console.print(f"\nResume with: [bold]{escape(resume_cmd(run, extra))}[/]", soft_wrap=True)


@contextmanager
def resume_on_stop(run: Run):
    """Any failure/stop inside prints the resume command."""
    try:
        yield
    except typer.Exit as e:
        if getattr(e, "exit_code", 0):
            print_resume_hint(run)
        raise
    except KeyboardInterrupt:
        print_resume_hint(run)
        raise typer.Exit(130)
    except Exception:
        print_resume_hint(run)
        raise


def print_qa(rep, show_text: bool = True) -> None:
    for e in rep.errors:
        console.print(f"  [red]ERROR[/] {escape(e)}")
    for w in rep.warnings:
        if not show_text and "; fix:" in w:
            w = w.split("; fix:")[0] + " (see the lyrics file)"
        console.print(f"  [yellow]warn[/]  {escape(w)}")
    console.print("[green]Lyrics QA passed[/]" if rep.ok else "[red]Lyrics QA FAILED[/]")


def show_lyrics(run: Run, show_text: bool = True) -> None:
    files = [f for f in (run.lyrics_ta, run.lyrics_tanglish) if f.exists() and f.read_text(encoding="utf-8").strip()]
    if not show_text:
        console.print("Lyrics files:")
        for f in files:
            console.print(f"  [cyan]{f}[/]")
        return
    f = files[0] if files else None
    if f:
        console.rule(f"Lyrics ({'Tamil' if f == run.lyrics_ta else 'Tanglish'})")
        console.print(escape(f.read_text(encoding="utf-8")))


def write_lyrics_into(run: Run, brief, backend: str = "auto", open_editor: bool = True) -> None:
    """Fill run with lyrics: parse an existing response.txt (resume) or ask the lyrics backend."""
    from .lyrics import (LyricsBackendError, generate_lyrics, has_content,  # noqa: PLC0415
                         lyrics_from_raw, save_lyrics)

    resp = run.path / "response.txt"
    try:
        if resp.exists() and has_content(resp.read_text(encoding="utf-8")):
            lyr = lyrics_from_raw(resp.read_text(encoding="utf-8"), "manual")
        else:
            lyr = generate_lyrics(brief, run.path, backend=backend,
                                  wait_for_paste=lambda pp, rp: _wait_for_paste(pp, rp, open_editor))
    except LyricsBackendError as e:
        _fail(str(e))
    save_lyrics(lyr, run.lyrics_ta, run.lyrics_tanglish, run.lyrics_meta)
    run.unmark_stages_from("lyrics")
    run.mark_stage("lyrics")
    written = [f.name for f in (run.lyrics_ta, run.lyrics_tanglish) if f.exists()]
    console.print(f"Lyrics written by [bold]{lyr.backend}[/]: {', '.join(written)}")


def do_lyrics(brief_path: Path, backend: str = "auto", open_editor: bool = True, show_text: bool = True) -> Run:
    from .lyrics_qa import qa_run  # noqa: PLC0415

    try:
        brief = load_brief(brief_path)
    except Exception as e:
        _fail(f"invalid brief {brief_path}:\n{e}")
    run = create_run(brief, brief_path)
    console.print(f"Run folder: [cyan]{escape(quote_path(run.path))}[/]  (short id: {short_ref(run)})")
    if brief.instrumental:
        console.print("Instrumental preset - lyrics skipped.")
        run.mark_stage("lyrics")
        return run
    with resume_on_stop(run):
        write_lyrics_into(run, brief, backend, open_editor)
    print_qa(qa_run(run, brief), show_text)
    if open_editor:
        for f in (run.lyrics_ta, run.lyrics_tanglish):
            if f.exists():
                _open_in_editor(f)
        console.print("Edit the lyrics files if needed; QA re-runs automatically before generation.")
    return run


@app.command()
def lyrics(
    brief: Path = typer.Argument(..., help="Brief YAML file"),
    backend: str = typer.Option("auto", help="auto|gemini|groq|ollama|manual"),
    open_editor: bool = typer.Option(True, "--open/--no-open", help="Open this run's response.txt (manual lyrics) and the lyrics files in the default editor"),
    no_preview_text: bool = typer.Option(False, "--no-preview-text", help="Print file paths instead of lyric text"),
) -> None:
    """Generate + QA lyrics for BRIEF into a new run folder."""
    run = do_lyrics(brief, backend, open_editor, show_text=not no_preview_text)
    print_next(cmd_for(run, "generate"), resume_cmd(run))


def approve_lyrics(run: Run, brief=None, *, ask: bool = True, override_qa: bool = False,
                   show_text: bool = True, interactive: bool = True) -> None:
    """QA loop before generation. Returns when approved; raises typer.Exit when the user quits.

    ask=False: no prompt when QA passes (still prompts on errors unless override_qa).
    interactive=False (--yes): never prompts; QA errors stop with the resume command unless override_qa.
    With QA errors the user can choose [y]es-anyway (logged in run.json / report.md).
    """
    from .lyrics_qa import qa_run  # noqa: PLC0415

    brief = brief or run.brief()
    if brief.instrumental:
        run.mark_stage("approved")
        return
    if not run.has_lyrics():
        _fail(f"no lyrics in {run.path}; write them (or paste into response.txt) and resume")
    first = True
    while True:
        rep = qa_run(run, brief)
        if ask or not rep.ok or first:
            show_lyrics(run, show_text) if (ask and first) else None
            print_qa(rep, show_text)
        first = False
        if rep.ok and (not ask or not interactive):
            break
        if not rep.ok and override_qa:
            console.print("[yellow]QA errors overridden (--override-qa)[/]")
            run.set_flag("qa_override", True)
            break
        if not rep.ok and not interactive:
            console.print("[red]Lyrics QA has errors.[/] Fix the lyrics files, or pass --override-qa to continue anyway.")
            print_resume_hint(run, " --override-qa")
            raise typer.Exit(1)
        choices = "[y]es-anyway / [r]e-check after editing / [q]uit" if not rep.ok else \
                  "[y]es / [r]e-check after editing / [q]uit"
        label = "QA has errors. Continue?" if not rep.ok else "Approve lyrics?"
        ans = ask_user(f"{label} {choices}", default="r" if not rep.ok else "y").strip().lower()
        if ans.startswith("q"):
            console.print("Stopped.")
            print_resume_hint(run)
            raise typer.Exit(0)
        if ans.startswith("r"):
            show_lyrics(run, show_text)
            continue
        if ans.startswith("y"):
            if not rep.ok:
                console.print("[yellow]QA overridden by user[/] (logged in report.md)")
            run.set_flag("qa_override", not rep.ok)
            break
    run.mark_stage("approved")


def announce_archive(run: Run, replace: bool) -> None:
    """Move the previous takes/scores/final away before new takes are made, and say where."""
    dest = run.archive_outputs(replace=replace)
    if dest is not None:
        console.print(f"[yellow]Archived the previous takes, transcripts, scores and final/ to[/] "
                      f"[cyan]{escape(quote_path(dest))}[/]", soft_wrap=True)
    elif replace:
        console.print("[yellow]Deleted the previous takes, transcripts, scores and final/ (--replace)[/]")


def eta_line(job: dict, n_takes: int) -> str:
    """'ETA ~ 14 min (load 7 + 2 x 3.5 min, from 5 past takes)' from model_cache/timings.json."""
    from . import server, timings  # noqa: PLC0415

    warm = server.is_idle()
    est = timings.estimate(n_takes, float(job["duration"]), job.get("model", ""), int(job.get("inference_steps", 8)),
                           with_load=not warm)
    return timings.eta_text(est, server_warm=warm)


def do_generate(run_ref: Path | str, takes: int = 4, backend: str = "auto", seed: int | None = None,
                import_zip: Path | None = None, model: str = "", steps: int = 8, approved: bool = False,
                override_qa: bool = False, show_text: bool = True, replace: bool = False,
                only_missing: bool = False, bpm: int | None = None, clarity: bool = False) -> Run:
    """only_missing: reuse job.json (same seeds and lyrics) and make only the takes that have no wav."""
    from . import generate as gen  # noqa: PLC0415

    try:
        run = open_run(run_ref)
    except FileNotFoundError as e:
        _fail(str(e))
    brief = run.brief()

    if import_zip:
        job = run.read_json(run.job_file)
        if not job:
            _fail(f"{quote_path(run.job_file)} not found: generate with --backend colab first so the zip can be checked")
        try:
            zp = gen.find_takes_zip(import_zip, run.name)
            warnings = gen.validate_meta(gen.read_zip_meta(zp), job, zp.name)
            if not job.get("only"):  # a full set of takes replaces the old one; a partial import adds to it
                announce_archive(run, replace)
            files = gen.import_takes(zp, run.takes_dir, job)
        except (gen.GenerationError, OSError, ValueError) as e:
            _fail(str(e))
        console.print(f"[green]Imported {len(files)} takes[/] from {escape(quote_path(zp))} into "
                      f"{escape(quote_path(run.takes_dir))}", soft_wrap=True)
        for w in warnings:
            console.print(f"  [yellow]warn[/] {escape(w)}")
        run.unmark_stages_from("generate")
        _report_missing(run)
        if not run.missing_takes():
            run.mark_stage("generate")
        return run

    try:
        b = gen.get_backend(backend)
    except gen.GenerationError as e:
        _fail(str(e))
    if b.name == "local":
        b.log = lambda line: console.print(line, markup=False, highlight=False, soft_wrap=True)

    missing = run.missing_takes() if only_missing else []
    if missing:
        job = run.read_json(run.job_file)
        job["only"] = missing
        model = job.get("model", "")
        console.print(f"Resuming generation: {len(job['takes']) - len(missing)} of {len(job['takes'])} takes exist; "
                      f"making only {', '.join(f'take_{i:02d}' for i in missing)} with the same seeds")
    else:
        tamil_text = tanglish_text = ""
        if not brief.instrumental:
            if not approved:  # re-check after manual edits; errors offer yes-anyway
                approve_lyrics(run, brief, ask=False, override_qa=override_qa, show_text=show_text)
            tamil_text = run.lyrics_ta.read_text(encoding="utf-8") if run.lyrics_ta.exists() else ""
            tanglish_text = run.lyrics_tanglish.read_text(encoding="utf-8") if run.lyrics_tanglish.exists() else ""
        model = model or gen.DEFAULT_MODEL.get(b.name, "acestep-v15-turbo")
        job = gen.build_job(run, brief, takes, seed, b.name, tamil_text, tanglish_text, steps=steps, model=model,
                            bpm=bpm, clarity=clarity)
        if job.get("clarity"):
            console.print(f"Clarity mode: {bpm or brief.effective_bpm} -> {job['bpm']} bpm, caption adds "
                          f"'{gen.CLARITY_TAGS}'")
        announce_archive(run, replace)
    n = len(job.get("only") or job["takes"])
    console.print(f"Backend [bold]{b.name}[/]: {escape(b.available()[1])}", soft_wrap=True)
    console.print(f"Caption: {escape(job['caption'])}", soft_wrap=True)
    console.print(f"Model {job.get('model')}; {n} take(s), seeds {job['base_seed']}..{job['base_seed'] + len(job['takes']) - 1}, "
                  f"{job['duration']} s, {job['bpm']} bpm")
    if b.name == "local":
        console.print(eta_line(job, n), soft_wrap=True)
    run.unmark_stages_from("generate")
    if b.name == "colab":
        gen.run_generation(run, job, b)
        console.print(
            f"\nWrote [cyan]{escape(quote_path(run.job_file))}[/]. Open notebooks/acestep_colab.ipynb in Google Colab (T4 GPU),\n"
            f"upload job.json, run all, download takes.zip, then:\n"
            f"  [bold]{escape(resume_cmd(run, ' --import takes.zip'))}[/]", soft_wrap=True
        )
        raise typer.Exit(0)
    try:
        if b.name == "local":
            console.print("Generating on this PC (first run downloads ~10 GB of weights; full log: "
                          f"{quote_path(run.path / 'local_generate.log')})", markup=False, soft_wrap=True)
            files = gen.run_generation(run, job, b)
        else:
            with console.status("Generating takes (Space queue can take a few minutes per take)..."):
                files = gen.run_generation(run, job, b)
    except gen.GenerationError as e:
        tip = ("Tip: close GPU-heavy apps (browser, Discord) and retry, or use --backend colab."
               if b.name == "local" else "Tip: try --backend local or --backend colab.")
        _fail(f"{e}\n{tip}")
    for f in files:
        console.print(f"  [green]+[/] {f.relative_to(run.path)}")
    if _report_missing(run, hint=False):
        raise typer.Exit(1)  # the caller's resume_on_stop prints the resume command
    run.mark_stage("generate")
    return run


def _report_missing(run: Run, hint: bool = True) -> bool:
    """Print which takes are missing after a partial batch. True if any are missing."""
    missing = run.missing_takes()
    if not missing:
        return False
    total = len(run.read_json(run.job_file).get("takes", []))
    console.print(f"[yellow]{total - len(missing)} of {total} takes were made; missing: "
                  f"{', '.join(f'take_{i:02d}' for i in missing)}.[/] Resume makes only the missing ones.")
    if hint:
        print_resume_hint(run)
    return True


@app.command()
def generate(
    run: str = typer.Argument(..., help="Run folder (path, name, or unique part of the name)"),
    takes: int = typer.Option(4, min=1, max=8, help="Number of takes (different seeds)"),
    backend: str = typer.Option("auto", help="auto (= MUSIC_BACKEND, default local) | local | hf_space | colab"),
    seed: int = typer.Option(None, help="Base seed (take i uses seed+i). Random if omitted."),
    model: str = typer.Option("", help="ACE-Step model (default: 2B turbo locally, xl-turbo on hf_space/Colab)"),
    steps: int = typer.Option(8, help="Diffusion steps (turbo: 8)"),
    import_zip: Path = typer.Option(None, "--import", help="Import takes.zip from the Colab notebook"),
    override_qa: bool = typer.Option(False, "--override-qa", help="Continue even if lyrics QA has errors"),
    no_preview_text: bool = typer.Option(False, "--no-preview-text", help="Print file paths instead of lyric text"),
    replace: bool = typer.Option(False, "--replace", help="Delete the previous takes/scores/final instead of archiving them"),
    bpm: int = typer.Option(None, min=40, max=220, help="Tempo for this generation (overrides the brief and preset)"),
    clarity: bool = typer.Option(False, "--clarity", help="Clearer words: 10% slower and 'clear diction, slow vocal delivery, vocals upfront' in the caption"),
) -> None:
    """Generate N takes for RUN (previous takes are moved to RUN/archive/<time>/ first)."""
    try:
        ref = open_run(run)
    except FileNotFoundError as e:
        _fail(str(e))
    with resume_on_stop(ref):
        r = do_generate(ref.path, takes, backend, seed, import_zip, model, steps, override_qa=override_qa,
                        show_text=not no_preview_text, replace=replace, bpm=bpm, clarity=clarity)
    print_next(cmd_for(r, "score"))


def print_scores(rows: list[dict], instrumental: bool, top: int | None = None) -> None:
    from rich.table import Table  # noqa: PLC0415

    from .report import quality_bar, verdict  # noqa: PLC0415

    t = Table(title="ranked takes")
    rated = any(r.get("rating") is not None for r in rows)
    cols = ["#", "take"] + (["you"] if rated else []) + ["score", "seed", "script"] + \
           ([] if instrumental else ["recall", "lenient", "name"]) + ["LUFS", "TP", "silence", "dur", "bar"]
    for c in cols:
        t.add_column(c)
    for i, r in enumerate(rows[:top] if top else rows, 1):
        ok = verdict(quality_bar(r, instrumental, mastered=False))
        cells = [str(i), r["take"]] + ([f"{r['rating']:g}" if r.get("rating") is not None else "-"] if rated else []) + \
                [f"{r['total']:.1f}", str(r.get("seed") or "-"), r.get("script") or "-"]
        if not instrumental:
            cells += [f"{r['recall']:.0%}" if r.get("recall") is not None else "-",
                      f"{r['recall_lenient']:.0%}" if r.get("recall_lenient") is not None else "-",
                      "yes" if r.get("name_heard") else "no"]
        cells += [f"{r['lufs']:.1f}" if isinstance(r.get("lufs"), float) else str(r.get("lufs")),
                  f"{r['true_peak']:.1f}" if isinstance(r.get("true_peak"), float) else str(r.get("true_peak")),
                  f"{r['max_inner_silence']:.1f}s", f"{r['duration']:.0f}s",
                  "[green]PASS[/]" if ok else "[red]FAIL[/]"]
        t.add_row(*cells)
    console.print(t)


def do_score(run_ref) -> tuple[Run, list[dict]]:
    from .report import write_report  # noqa: PLC0415
    from .score import score_run  # noqa: PLC0415

    try:
        run = open_run(run_ref)
    except FileNotFoundError as e:
        _fail(str(e))
    brief = run.brief()
    try:
        with console.status("Scoring takes (whisper transcription on first run can take a while)...") as st:
            results = score_run(run, progress=lambda p: st.update(f"Scoring {p.name}..."))
    except FileNotFoundError as e:
        _fail(str(e))
    from .score import ranked  # noqa: PLC0415

    rows = ranked(run, [r.row() for r in results])
    write_report(run, rows)
    run.unmark_stages_from("score")
    run.mark_stage("score")
    print_scores(rows, brief.instrumental)
    console.print(f"Wrote {run.scores_csv.name}, {run.report_file.name}")
    return run, rows


@app.command()
def score(run: str = typer.Argument(..., help="Run folder (path, name, or unique part)")) -> None:
    """Score and rank the takes of RUN (writes scores.csv and report.md)."""
    r, rows = do_score(run)
    if rows:
        best = f" {int(rows[0]['take'].split('_')[-1])}"
        print_next(*([] if r.brief().instrumental else [cmd_for(r, "listen")]), cmd_for(r, "pick", best))


def _tags_for(run: Run, take_n: int):
    from . import config  # noqa: PLC0415
    from .post import Tags  # noqa: PLC0415

    brief = run.brief()
    meta = run.read_json(run.lyrics_meta)
    job = run.read_json(run.job_file)
    seed = next((t["seed"] for t in job.get("takes", []) if t["index"] == take_n), None)
    title = meta.get("title") or brief.title or (f"{brief.recipient_name} - {brief.occasion}".strip(" -") or brief.preset)
    return Tags(
        title=title,
        artist=config.env("ARTIST_NAME", "paattu-studio"),
        album=brief.occasion or brief.preset,
        comment=" | ".join(x for x in ("ACE-Step 1.5 (MIT)", job.get("model", ""), f"seed {seed}" if seed is not None else "", f"run {run.name}") if x),
        year=str(__import__("datetime").date.today().year),
    )


def do_pick(run_ref, take_n: int, video: bool = True, stems: bool = False, vocal_gain_db: float = 0.0,
            background: Path | None = None) -> Run:
    import shutil  # noqa: PLC0415

    from . import post  # noqa: PLC0415
    from .audio import analyze  # noqa: PLC0415
    from .preview import make_preview  # noqa: PLC0415
    from .report import write_report  # noqa: PLC0415

    try:
        run = open_run(run_ref)
        src = run.take(take_n)
    except FileNotFoundError as e:
        _fail(str(e))
    brief = run.brief()
    tags = _tags_for(run, take_n)
    fd = run.final_dir
    fd.mkdir(exist_ok=True)

    with console.status(f"Mastering {src.name}..."):
        if stems and not brief.instrumental:
            if not post.demucs_available():
                console.print("[yellow]demucs not installed - skipping stems (see requirements-gpu.txt)[/]")
            else:
                st = post.split_stems(src, fd)
                post.master(st["no_vocals"], fd, tags, name="instrumental")
                if vocal_gain_db:
                    src = post.rebalance(st["vocals"], st["no_vocals"], fd / "_rebalanced.wav", vocal_gain_db)
        out = post.master(src, fd, tags, name="final")
        (fd / "_rebalanced.wav").unlink(missing_ok=True)
    console.print(f"  [green]+[/] {out['wav'].name}, {out['mp3'].name}")

    with console.status("Making watermarked preview..."):
        from .video import chorus_start  # noqa: PLC0415

        chorus_at = chorus_start(run, take_n, out["wav"], brief)
        prev = make_preview(out["wav"], fd / "preview.mp3", chorus_at=chorus_at)
    console.print(f"  [green]+[/] {prev.name} (starts "
                  + (f"at the first chorus, {chorus_at:.1f} s)" if chorus_at is not None else "25% in; chorus not found)"))

    if not brief.instrumental:
        for f in (run.lyrics_ta, run.lyrics_tanglish):
            if f.exists():
                shutil.copy2(f, fd / f.name)

    if video:
        try:
            from .video import render_videos  # noqa: PLC0415

            with console.status("Rendering lyric videos..."):
                vids = render_videos(run, take_n, out["wav"], background=background)
            for v in vids:
                console.print(f"  [green]+[/] {v.name}")
        except ImportError:
            console.print("[yellow]video module not available yet[/]")
        except Exception as e:
            console.print(f"[yellow]video skipped: {e}[/]")

    final_metrics = analyze(out["wav"]).to_dict()
    from .score import ranked  # noqa: PLC0415

    scores = run.read_json(run.scores_json) if run.scores_json.exists() else []
    scores = ranked(run, scores) if scores else [{"take": src.stem, "total": 0.0}]
    picked = f"take_{take_n:02d}"
    write_report(run, scores, final=final_metrics, picked=picked)
    run.set_flag("picked", take_n)
    run.mark_stage("pick")
    passed = bool((run.flag("verdict") or {}).get("pass"))
    console.print(f"\nFinal: {final_metrics['lufs']:.1f} LUFS, {final_metrics['true_peak']:.1f} dBTP, "
                  f"{final_metrics['duration']:.1f} s -> [bold]{'[green]PASS' if passed else '[red]FAIL'}[/]")
    console.print(f"Report: [cyan]{escape(quote_path(run.report_file))}[/]")
    print_play_summary(run)
    return run


def print_play_summary(run: Run) -> None:
    """The files to play before sending, and the deliver command."""
    fd = run.final_dir
    files = [("full song", fd / "final.mp3"), ("preview (send before payment)", fd / "preview.mp3"),
             ("video", fd / "video_9x16.mp4")]
    console.rule("Play these before you send anything")
    for label, f in files:
        if f.exists():
            console.print(f"  {label + ':':31} [cyan]{escape(quote_path(f))}[/]", soft_wrap=True)
    ratings = run.flag("ratings") or {}
    if not ratings and not run.brief().instrumental:
        console.print("  [yellow]No ratings yet: your ears decide, not the score. "
                      f"Rate with {escape(cmd_for(run, 'listen'))}[/]", soft_wrap=True)
    console.print(f"When it sounds right: [bold]{escape(cmd_for(run, 'deliver'))}[/]", soft_wrap=True)


@app.command()
def deliver(run: str = typer.Argument(..., help="Run folder (path, name, or unique part, e.g. 115951)")) -> None:
    """Make RUN/deliver/ with final.mp3, the 2 videos, lyrics, preview.mp3 and ready WhatsApp messages."""
    from .deliver import build_delivery  # noqa: PLC0415

    try:
        r = open_run(run)
        d = build_delivery(r)
    except FileNotFoundError as e:
        _fail(str(e))
    show_run_id(r.path)
    for name in d.copied:
        console.print(f"  [green]+[/] {name}")
    for name in d.missing:
        console.print(f"  [yellow]missing:[/] {name} (re-run pick to make it)")
    console.print("\n1. Before payment: send [bold]preview.mp3[/] with the text in [bold]preview_message.txt[/].\n"
                  "2. After payment: send final.mp3, the 2 videos and the lyrics with the text in "
                  "[bold]whatsapp_message.txt[/].")
    console.print(f"\nDeliver folder: [cyan]{escape(quote_path(d.folder))}[/]", soft_wrap=True)


@app.command()
def pick(
    run: str = typer.Argument(..., help="Run folder (path, name, or unique part)"),
    take: int = typer.Argument(..., help="Take number, e.g. 2 for take_02.wav"),
    video: bool = typer.Option(True, "--video/--no-video", help="Render lyric videos"),
    stems: bool = typer.Option(False, help="demucs split: instrumental.wav (+ vocal rebalance)"),
    vocal_gain: float = typer.Option(0.0, help="Vocal level change in dB when --stems is used"),
    background: Path = typer.Option(None, help="Background image for the video"),
) -> None:
    """Pick TAKE, then master + preview (+ video) into RUN/final/."""
    do_pick(run, take, video, stems, vocal_gain, background)


def do_listen(run: Run, top: int = 3, takes: list[int] | None = None) -> list[dict]:
    """Play the top takes one by one and ask your clarity + overall rating (1-5, Enter skips).
    Saves run.json["ratings"], re-ranks, rewrites report.md; returns the ranked rows."""
    import json  # noqa: PLC0415
    from datetime import datetime  # noqa: PLC0415

    from . import listen as lis  # noqa: PLC0415
    from .report import write_report  # noqa: PLC0415
    from .score import ranked  # noqa: PLC0415

    if not run.scores_json.exists():
        _fail(f"no scores yet: run {cmd_for(run, 'score')} first")
    rows = ranked(run, json.loads(run.scores_json.read_text(encoding="utf-8")))
    order = [f"take_{n:02d}" for n in takes] if takes else [r["take"] for r in rows[:top]]
    ratings = dict(run.flag("ratings") or {})
    console.print("Each take opens in your music player. Rate it 1 (bad) to 5 (great); Enter skips.\n"
                  "  clarity = can you understand the words?   overall = would you send this to the customer?\n"
                  "  [bold]The player may take the keyboard: click back in this terminal window before you type.[/]")

    def one_round() -> int:
        saved = 0
        for i, name in enumerate(order, 1):
            wav = run.takes_dir / f"{name}.wav"
            if not wav.exists():
                console.print(f"[yellow]{name}.wav not found, skipped[/]")
                continue
            console.print(f"\n[bold]{i}/{len(order)}: {name}[/]  {escape(quote_path(wav))}", soft_wrap=True)
            lis.play(wav)
            clarity = lis.ask_rating("  clarity 1-5")
            overall = lis.ask_rating("  overall 1-5")
            if clarity is None and overall is None:
                console.print(f"  {name} skipped (nothing typed)")
                continue
            ratings[name] = {"clarity": clarity, "overall": overall,
                             "at": datetime.now().isoformat(timespec="seconds")}
            run.set_flag("ratings", ratings)  # saved after each take, so Ctrl+C keeps what you rated
            saved += 1
            console.print(f"  [green]saved:[/] {name} clarity {clarity if clarity is not None else '-'}, "
                          f"overall {overall if overall is not None else '-'}")
        return saved

    if not one_round() and order:
        console.print("[yellow]No ratings saved. Did the music player take the keyboard? "
                      "Click this terminal window first, then type the numbers.[/]")
        if typer.confirm("Rate again?", default=True):
            one_round()
    rows = ranked(run, rows)
    if run.final_dir.joinpath("final.wav").exists() and run.flag("picked"):
        from .audio import analyze  # noqa: PLC0415

        write_report(run, rows, final=analyze(run.final_dir / "final.wav").to_dict(),
                     picked=f"take_{int(run.flag('picked')):02d}")
    else:
        write_report(run, rows)
    print_scores(rows, run.brief().instrumental, top=max(top, len(order)))
    return rows


@app.command()
def listen(
    run: str = typer.Argument(..., help="Run folder (path, name, or unique part)"),
    top: int = typer.Option(3, min=1, max=8, help="How many of the top-ranked takes to play"),
    take: list[int] = typer.Option(None, "--take", help="Play only these take numbers (repeatable)"),
) -> None:
    """Play the top takes, rate clarity + overall 1-5; rated takes then rank first."""
    try:
        r = open_run(run)
    except FileNotFoundError as e:
        _fail(str(e))
    rows = do_listen(r, top=top, takes=take or None)
    if rows:
        print_next(cmd_for(r, "pick", f" {int(rows[0]['take'].split('_')[-1])}"))


def continue_pipeline(run: Run, *, takes: int = 4, backend: str = "auto", lyrics_backend: str = "auto",
                      seed: int | None = None, video: bool = True, stems: bool = False,
                      background: Path | None = None, yes: bool = False, override_qa: bool = False,
                      show_text: bool = True, import_zip: Path | None = None, replace: bool = False,
                      bpm: int | None = None, clarity: bool = False, open_editor: bool = True) -> None:
    """Run every stage that is not done yet: lyrics -> approve -> generate -> score -> pick."""
    import json  # noqa: PLC0415

    b = run.brief()
    done = run.completed_stages()
    console.print(f"Run [cyan]{escape(quote_path(run.path))}[/] (short id {short_ref(run)}); "
                  f"done: {', '.join(done) or 'nothing yet'}", soft_wrap=True)
    if "lyrics" not in done:
        write_lyrics_into(run, b, lyrics_backend, open_editor)
        done = run.completed_stages()

    if import_zip:
        do_generate(run.path, import_zip=import_zip, replace=replace)
        if run.missing_takes():
            raise typer.Exit(1)
    elif "generate" not in done and run.takes() and run.missing_takes():
        # a batch stopped part-way: make only the missing takes, same job.json (seeds + lyrics)
        do_generate(run.path, backend=backend, only_missing=True)
    elif "generate" not in done:
        if not b.instrumental:
            approve_lyrics(run, b, ask=not yes, show_text=show_text, interactive=not yes,
                           override_qa=override_qa or ("approved" in done and bool(run.flag("qa_override"))))
        do_generate(run.path, takes, backend, seed, approved=True, replace=replace,
                    bpm=bpm, clarity=clarity)  # colab exports and exits
    done = run.completed_stages()

    if "score" not in done:
        _, rows = do_score(run.path)
    else:
        from .score import ranked  # noqa: PLC0415

        rows = ranked(run, json.loads(run.scores_json.read_text(encoding="utf-8")))
        console.print(f"Scores already in {run.scores_json.name}")
    if not rows:
        _fail("no scored takes")

    if "pick" in done:
        console.print(f"Already picked take {run.flag('picked', '?')}; outputs in [cyan]{escape(quote_path(run.final_dir))}[/]")
        console.print(f"Report: [cyan]{escape(quote_path(run.report_file))}[/]")
        print_play_summary(run)
        return
    if not yes and not b.instrumental and not run.flag("ratings") and \
            typer.confirm("Listen to the top takes and rate them now? (rated takes rank first)", default=True):
        rows = do_listen(run, top=min(3, len(rows)))
    console.rule("Top 3")
    print_scores(rows, b.instrumental, top=3)
    best = int(rows[0]["take"].split("_")[-1])
    take_n = best if yes else typer.prompt("Pick take number", default=best, type=int)
    do_pick(run.path, take_n, video, stems, 0.0, background)
    console.print(f"\n[bold green]Done.[/] Outputs in [cyan]{escape(quote_path(run.final_dir))}[/]")


@app.command()
def make(
    brief: Path = typer.Argument(..., help="Brief YAML file"),
    takes: int = typer.Option(4, min=1, max=8),
    backend: str = typer.Option("auto", help="Music backend: auto (= MUSIC_BACKEND, default local) | local | hf_space | colab"),
    lyrics_backend: str = typer.Option("auto", help="auto|gemini|groq|ollama|manual"),
    seed: int = typer.Option(None),
    video: bool = typer.Option(True, "--video/--no-video"),
    stems: bool = typer.Option(False),
    background: Path = typer.Option(None),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the approval pauses (auto-pick the best take)"),
    override_qa: bool = typer.Option(False, "--override-qa", help="Continue even if lyrics QA has errors"),
    no_preview_text: bool = typer.Option(False, "--no-preview-text", help="Print file paths instead of lyric text"),
    replace: bool = typer.Option(False, "--replace", help="Delete old takes/scores/final instead of archiving them"),
    bpm: int = typer.Option(None, min=40, max=220, help="Tempo for this generation (overrides the brief and preset)"),
    clarity: bool = typer.Option(False, "--clarity", help="Clearer words: 10% slower and 'clear diction, slow vocal delivery, vocals upfront' in the caption"),
    open_editor: bool = typer.Option(True, "--open/--no-open", help="Manual lyrics: open THIS run's prompt.txt and response.txt in the default editor"),
) -> None:
    """Full pipeline: lyrics -> approval -> generate -> score -> top 3 -> pick -> outputs."""
    try:
        b = load_brief(brief)
    except Exception as e:
        _fail(f"invalid brief {brief}:\n{e}")
    run = create_run(b, brief)
    with resume_on_stop(run):
        continue_pipeline(run, takes=takes, backend=backend, lyrics_backend=lyrics_backend, seed=seed,
                          video=video, stems=stems, background=background, yes=yes,
                          override_qa=override_qa, show_text=not no_preview_text, replace=replace,
                          bpm=bpm, clarity=clarity, open_editor=open_editor)


@app.command()
def resume(
    run: str = typer.Argument(..., help="Run folder (path, name, or unique part)"),
    takes: int = typer.Option(4, min=1, max=8),
    backend: str = typer.Option("auto", help="Music backend: auto (= MUSIC_BACKEND, default local) | local | hf_space | colab"),
    lyrics_backend: str = typer.Option("auto", help="auto|gemini|groq|ollama|manual (only if lyrics are missing)"),
    seed: int = typer.Option(None),
    video: bool = typer.Option(True, "--video/--no-video"),
    stems: bool = typer.Option(False),
    background: Path = typer.Option(None),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the approval pauses (auto-pick the best take)"),
    override_qa: bool = typer.Option(False, "--override-qa", help="Continue even if lyrics QA has errors"),
    no_preview_text: bool = typer.Option(False, "--no-preview-text", help="Print file paths instead of lyric text"),
    import_zip: Path = typer.Option(None, "--import", help="Import takes.zip from the Colab notebook, then continue"),
    replace: bool = typer.Option(False, "--replace", help="Delete old takes/scores/final instead of archiving them"),
    bpm: int = typer.Option(None, min=40, max=220, help="Tempo for this generation (overrides the brief and preset)"),
    clarity: bool = typer.Option(False, "--clarity", help="Clearer words: 10% slower and 'clear diction, slow vocal delivery, vocals upfront' in the caption"),
    open_editor: bool = typer.Option(True, "--open/--no-open", help="Manual lyrics: open THIS run's prompt.txt and response.txt in the default editor"),
) -> None:
    """Continue RUN from its last completed stage using the files already in the folder."""
    try:
        r = open_run(run)
    except FileNotFoundError as e:
        _fail(str(e))
    with resume_on_stop(r):
        continue_pipeline(r, takes=takes, backend=backend, lyrics_backend=lyrics_backend, seed=seed,
                          video=video, stems=stems, background=background, yes=yes, override_qa=override_qa,
                          show_text=not no_preview_text, import_zip=import_zip, replace=replace,
                          bpm=bpm, clarity=clarity, open_editor=open_editor)


def _run_or_latest(run: str | None) -> Run:
    from .runs import latest_run  # noqa: PLC0415

    if run:
        try:
            return open_run(run)
        except FileNotFoundError as e:
            _fail(str(e))
    r = latest_run()
    if r is None:
        _fail("no runs yet")
    return r


@app.command()
def report(run: str = typer.Argument(None, help="Run folder (default: the latest run)")) -> None:
    """Print report.md of RUN (or of the latest run)."""
    r = _run_or_latest(run)
    if r.report_file.exists():
        console.print(r.report_file.read_text(encoding="utf-8"), markup=False, highlight=False, soft_wrap=True)
        console.print(f"({r.report_file})", markup=False, highlight=False, soft_wrap=True)
        return
    console.print(f"No report.md yet for {r.name} (stage: {r.last_stage()}).", markup=False, soft_wrap=True)
    qa = r.read_json(r.qa_file)
    if qa:
        console.print(f"Lyrics QA: {'ok' if qa.get('ok') else 'FAILED'}" +
                      (" (overridden by user)" if r.flag("qa_override") else ""), markup=False, soft_wrap=True)
        for e in qa.get("errors", []):
            console.print(f"  ERROR {e}", markup=False, highlight=False, soft_wrap=True)
        for w in qa.get("warnings", []):
            console.print(f"  warn  {w}", markup=False, highlight=False, soft_wrap=True)
    nxt = r.next_stage()
    if nxt:
        console.print(f"Next stage: {nxt}. Continue with: {resume_cmd(r)}", markup=False, soft_wrap=True)


@app.command("runs")
def runs_cmd(limit: int = typer.Option(15, help="How many recent runs to show")) -> None:
    """List recent runs with their last stage and PASS/FAIL."""
    from rich.table import Table  # noqa: PLC0415

    from .report import report_result  # noqa: PLC0415
    from .runs import list_runs  # noqa: PLC0415

    runs = list_runs()[-limit:][::-1]
    if not runs:
        console.print("No runs yet.")
        return
    t = Table(title="recent runs")
    for c in ("run", "stage", "result"):
        t.add_column(c, overflow="fold")
    for r in runs:
        res = report_result(r)
        color = "green" if res.startswith(("PASS", "QA ok")) else ("red" if "FAIL" in res else "white")
        t.add_row(r.name, r.last_stage(), f"[{color}]{escape(res)}[/]")
    console.print(t)


@app.command("local-test")
def local_test(
    duration: int = typer.Option(30, min=10, max=240, help="Seconds of music"),
    steps: int = typer.Option(8, help="Inference steps"),
    seed: int = typer.Option(42),
) -> None:
    """Generate one instrumental test take on this PC's GPU and report time + VRAM peak."""
    import json  # noqa: PLC0415
    import time  # noqa: PLC0415
    from types import SimpleNamespace  # noqa: PLC0415

    from . import config  # noqa: PLC0415
    from . import generate as gen  # noqa: PLC0415
    from .brief import Brief  # noqa: PLC0415

    b = gen.LocalBackend(log=lambda line: console.print(line, markup=False, highlight=False, soft_wrap=True))
    ok, why = b.available()
    if not ok:
        _fail(why)
    brief = Brief(preset="reel_background", title="local test", length="short")
    job = gen.build_job(SimpleNamespace(name="local-test"), brief, 1, seed, "local", steps=steps,
                        model=gen.DEFAULT_MODEL["local"])
    job["duration"] = duration
    out = config.model_cache() / "local_test" / "takes"
    b.log_file = out.parent / "local_generate.log"
    console.print(f"Test: {duration} s instrumental, {steps} steps, {job['model']}; caption: {job['caption']}",
                  markup=False, soft_wrap=True)
    t0 = time.monotonic()
    try:
        files = b.generate(job, out)
    except gen.GenerationError as e:
        _fail(f"{e}")
    secs = time.monotonic() - t0
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    t = meta["takes"][0]
    console.print(f"\n[bold green]OK[/] {files[0]}", soft_wrap=True)
    console.print(f"Generation {t.get('seconds', 0):.0f} s (wall clock incl. model load {secs:.0f} s), "
                  f"VRAM peak {meta.get('vram_peak_gb', 0):.2f} GB on {meta.get('gpu')}"
                  + (f"; fallbacks: {', '.join(t['fallbacks'])}" if t.get("fallbacks") else ""))


@app.command("space-info")
def space_info(space: str = typer.Option("", help="Space id (default: ACESTEP_SPACE or ACE-Step/Ace-Step-v1.5)")) -> None:
    """Print the Hugging Face Space API so data/acestep_space_map.yaml can be mapped."""
    from .generate import SPACE_MAP, space_api  # noqa: PLC0415

    try:
        text = space_api(space)
    except Exception as e:
        _fail(f"could not reach Space: {e}")
    print(text)
    console.print(f"\nArgument mapping lives in [cyan]{SPACE_MAP}[/].")
