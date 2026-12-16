"""Pipeline commands (lyrics, generate, score, pick, make, space-info)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import typer

from .brief import load_brief
from .cli import _fail, app, console
from .runs import Run, create_run, open_run


def _open_in_editor(path: Path) -> None:
    try:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            import subprocess  # noqa: PLC0415

            subprocess.Popen(["xdg-open" if sys.platform.startswith("linux") else "open", str(path)])
    except Exception as e:
        console.print(f"[yellow]Could not open editor ({e}); edit {path} manually.[/]")


def _wait_for_paste(prompt_path: Path, response_path: Path) -> None:
    console.print(
        "\n[bold]Manual lyrics mode[/] (no LLM key found).\n"
        f"1. Open [cyan]{prompt_path}[/] and paste it into any free chatbot.\n"
        f"2. Paste the full reply into [cyan]{response_path}[/] and save.\n"
    )
    _open_in_editor(prompt_path)
    _open_in_editor(response_path)
    while True:
        typer.prompt("Press Enter when response.txt is saved", default="", show_default=False)
        if response_path.read_text(encoding="utf-8").strip():
            return
        console.print("[yellow]response.txt is still empty.[/]")


def print_qa(rep) -> None:
    for e in rep.errors:
        console.print(f"  [red]ERROR[/] {e}")
    for w in rep.warnings:
        console.print(f"  [yellow]warn[/]  {w}")
    console.print("[green]Lyrics QA passed[/]" if rep.ok else "[red]Lyrics QA FAILED[/]")


def do_lyrics(brief_path: Path, backend: str = "auto", open_editor: bool = True) -> Run:
    from .lyrics import LyricsBackendError, generate_lyrics, save_lyrics  # noqa: PLC0415
    from .lyrics_qa import qa_run  # noqa: PLC0415

    try:
        brief = load_brief(brief_path)
    except Exception as e:
        _fail(f"invalid brief {brief_path}:\n{e}")
    run = create_run(brief, brief_path)
    console.print(f"Run folder: [cyan]{run.path}[/]")
    if brief.instrumental:
        console.print("Instrumental preset - lyrics skipped.")
        return run
    try:
        lyr = generate_lyrics(brief, run.path, backend=backend, wait_for_paste=_wait_for_paste)
    except LyricsBackendError as e:
        _fail(str(e))
    save_lyrics(lyr, run.lyrics_ta, run.lyrics_tanglish, run.lyrics_meta)
    console.print(f"Lyrics written by [bold]{lyr.backend}[/]: {run.lyrics_ta.name}, {run.lyrics_tanglish.name}")
    rep = qa_run(run, brief)
    print_qa(rep)
    if open_editor:
        _open_in_editor(run.lyrics_ta)
        _open_in_editor(run.lyrics_tanglish)
        console.print("Edit the lyrics files if needed; QA re-runs automatically before generation.")
    return run


@app.command()
def lyrics(
    brief: Path = typer.Argument(..., help="Brief YAML file"),
    backend: str = typer.Option("auto", help="auto|gemini|groq|ollama|manual"),
    open_editor: bool = typer.Option(True, "--open/--no-open", help="Open lyrics in the default editor"),
) -> None:
    """Generate + QA lyrics for BRIEF into a new run folder."""
    run = do_lyrics(brief, backend, open_editor)
    console.print(f"\nNext: [bold]python -m paattu generate {run.path}[/]")


def do_generate(run_ref: Path | str, takes: int = 4, backend: str = "auto", seed: int | None = None,
                import_zip: Path | None = None, model: str = "", steps: int = 8) -> Run:
    from . import generate as gen  # noqa: PLC0415
    from .lyrics_qa import qa_run  # noqa: PLC0415

    try:
        run = open_run(run_ref)
    except FileNotFoundError as e:
        _fail(str(e))
    brief = run.brief()

    if import_zip:
        files = gen.import_takes(import_zip, run.takes_dir)
        console.print(f"[green]Imported {len(files)} takes[/] into {run.takes_dir}")
        return run

    tamil_text = tanglish_text = ""
    if not brief.instrumental:
        if not run.lyrics_ta.exists():
            _fail(f"no lyrics in {run.path}; run `python -m paattu lyrics BRIEF` first")
        rep = qa_run(run, brief)  # re-check after manual edits
        print_qa(rep)
        if not rep.ok:
            _fail("fix the lyrics (see errors above) and re-run generate")
        tamil_text = run.lyrics_ta.read_text(encoding="utf-8")
        tanglish_text = run.lyrics_tanglish.read_text(encoding="utf-8") if run.lyrics_tanglish.exists() else ""

    try:
        b = gen.get_backend(backend)
    except gen.GenerationError as e:
        _fail(str(e))
    model = model or gen.DEFAULT_MODEL.get(b.name, "acestep-v15-turbo")
    job = gen.build_job(run, brief, takes, seed, b.name, tamil_text, tanglish_text, steps=steps, model=model)
    console.print(f"Backend [bold]{b.name}[/]: {b.available()[1]}")
    console.print(f"Caption: {job['caption']}")
    console.print(f"Model {model}; {takes} takes, seeds {job['base_seed']}..{job['base_seed'] + takes - 1}, {job['duration']} s, {job['bpm']} bpm")
    if b.name == "colab":
        gen.run_generation(run, job, b)
        console.print(
            f"\nWrote [cyan]{run.job_file}[/]. Open notebooks/acestep_colab.ipynb in Google Colab (T4 GPU),\n"
            f"upload job.json, run all, download takes.zip, then:\n"
            f"  [bold]python -m paattu generate {run.path} --backend colab --import takes.zip[/]"
        )
        raise typer.Exit(0)
    try:
        with console.status("Generating takes (Space queue can take a few minutes per take)..."):
            files = gen.run_generation(run, job, b)
    except gen.GenerationError as e:
        _fail(f"{e}\nTip: try --backend colab, or set HF_TOKEN for more ZeroGPU quota.")
    for f in files:
        console.print(f"  [green]+[/] {f.relative_to(run.path)}")
    return run


@app.command()
def generate(
    run: str = typer.Argument(..., help="Run folder (path, name, or unique part of the name)"),
    takes: int = typer.Option(4, min=1, max=8, help="Number of takes (different seeds)"),
    backend: str = typer.Option("auto", help="auto|hf_space|local|colab"),
    seed: int = typer.Option(None, help="Base seed (take i uses seed+i). Random if omitted."),
    model: str = typer.Option("", help="ACE-Step model (default: xl-turbo on hf_space, turbo locally/Colab)"),
    steps: int = typer.Option(8, help="Diffusion steps (turbo: 8)"),
    import_zip: Path = typer.Option(None, "--import", help="Import takes.zip from the Colab notebook"),
) -> None:
    """Generate N takes for RUN."""
    r = do_generate(run, takes, backend, seed, import_zip, model, steps)
    console.print(f"\nNext: [bold]python -m paattu score {r.path}[/]")


def print_scores(rows: list[dict], instrumental: bool, top: int | None = None) -> None:
    from rich.table import Table  # noqa: PLC0415

    from .report import quality_bar, verdict  # noqa: PLC0415

    t = Table(title="ranked takes")
    cols = ["#", "take", "score", "seed", "script"] + ([] if instrumental else ["recall", "name"]) + \
           ["LUFS", "TP", "silence", "dur", "bar"]
    for c in cols:
        t.add_column(c)
    for i, r in enumerate(rows[:top] if top else rows, 1):
        ok = verdict(quality_bar(r, instrumental, mastered=False))
        cells = [str(i), r["take"], f"{r['total']:.1f}", str(r.get("seed") or "-"), r.get("script") or "-"]
        if not instrumental:
            cells += [f"{r['recall']:.0%}" if r.get("recall") is not None else "-", "yes" if r.get("name_heard") else "no"]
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
    rows = [r.row() for r in results]
    write_report(run, rows)
    print_scores(rows, brief.instrumental)
    console.print(f"Wrote {run.scores_csv.name}, {run.report_file.name}")
    return run, rows


@app.command()
def score(run: str = typer.Argument(..., help="Run folder (path, name, or unique part)")) -> None:
    """Score and rank the takes of RUN (writes scores.csv and report.md)."""
    r, rows = do_score(run)
    if rows:
        console.print(f"\nNext: [bold]python -m paattu pick {r.name} {int(rows[0]['take'].split('_')[-1])}[/]")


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
        prev = make_preview(out["wav"], fd / "preview.mp3")
    console.print(f"  [green]+[/] {prev.name}")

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
    scores = run.read_json(run.scores_json) if run.scores_json.exists() else []
    if not scores:
        scores = [{"take": src.stem, "total": 0.0}]
    picked = f"take_{take_n:02d}"
    write_report(run, scores, final=final_metrics, picked=picked)
    rep = run.report_file.read_text(encoding="utf-8")
    passed = "Overall: **PASS**" in rep
    console.print(f"\nFinal: {final_metrics['lufs']:.1f} LUFS, {final_metrics['true_peak']:.1f} dBTP, "
                  f"{final_metrics['duration']:.1f} s -> [bold]{'[green]PASS' if passed else '[red]FAIL'}[/]")
    console.print(f"Report: [cyan]{run.report_file}[/]")
    return run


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


@app.command()
def make(
    brief: Path = typer.Argument(..., help="Brief YAML file"),
    takes: int = typer.Option(4, min=1, max=8),
    backend: str = typer.Option("auto", help="Music backend: auto|hf_space|local|colab"),
    lyrics_backend: str = typer.Option("auto", help="auto|gemini|groq|ollama|manual"),
    seed: int = typer.Option(None),
    video: bool = typer.Option(True, "--video/--no-video"),
    stems: bool = typer.Option(False),
    background: Path = typer.Option(None),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the approval pauses (auto-pick the best take)"),
) -> None:
    """Full pipeline: lyrics -> approval -> generate -> score -> top 3 -> pick -> outputs."""
    from .lyrics_qa import qa_run  # noqa: PLC0415

    run = do_lyrics(brief, lyrics_backend, open_editor=not yes)
    b = run.brief()
    if not b.instrumental:
        while True:
            console.rule("Lyrics (Tamil)")
            console.print(run.lyrics_ta.read_text(encoding="utf-8"))
            if yes:
                break
            ans = typer.prompt("Approve lyrics? [y]es / [r]e-check after editing / [q]uit", default="y").lower()
            if ans.startswith("q"):
                console.print(f"Stopped. Resume later with: python -m paattu generate {run.name}")
                raise typer.Exit(0)
            if ans.startswith("r"):
                print_qa(qa_run(run, b))
                continue
            break
    if backend == "colab":
        do_generate(run.path, takes, "colab", seed)  # exits after exporting
    do_generate(run.path, takes, backend, seed)
    _, rows = do_score(run.path)
    console.rule("Top 3")
    print_scores(rows, b.instrumental, top=3)
    best = int(rows[0]["take"].split("_")[-1])
    if yes:
        take_n = best
    else:
        take_n = typer.prompt("Pick take number", default=best, type=int)
    do_pick(run.path, take_n, video, stems, 0.0, background)
    console.print(f"\n[bold green]Done.[/] Outputs in [cyan]{run.final_dir}[/]")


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
