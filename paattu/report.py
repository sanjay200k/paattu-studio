"""Quality bar evaluation and report.md (PASS/FAIL) for a run."""
from __future__ import annotations

import math
from datetime import datetime

from . import config


def _fmt(v, nd=2) -> str:
    if v is None:
        return "-"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, float):
        return "-inf" if not math.isfinite(v) else f"{v:.{nd}f}"
    return str(v)


def quality_bar(row: dict, instrumental: bool, mastered: bool) -> list[tuple[str, str, bool | None]]:
    """[(check, value, ok)] ; ok None = not applicable. Loudness/peak only judged when mastered."""
    checks: list[tuple[str, str, bool | None]] = []
    if not instrumental:
        rec = row.get("recall")
        checks.append((f"lyric words recognised >= {config.QB_MIN_RECALL:.0%}",
                       "-" if rec is None else f"{rec:.0%}", None if rec is None else rec >= config.QB_MIN_RECALL))
        nh = row.get("name_heard")
        checks.append(("recipient name heard", _fmt(nh), nh))
    tp, cr = row.get("true_peak"), row.get("clip_ratio") or 0
    lufs = row.get("lufs")
    sil = row.get("max_inner_silence")
    if mastered:
        checks.append((f"no clipping (true peak <= {config.QB_MAX_TRUE_PEAK} dBTP)", f"{_fmt(tp)} dBTP",
                       tp is not None and tp <= config.QB_MAX_TRUE_PEAK and cr < 1e-4))
        checks.append((f"loudness {config.QB_TARGET_LUFS:.0f} +-{config.QB_LUFS_TOL:.0f} LUFS", f"{_fmt(lufs)} LUFS",
                       lufs is not None and math.isfinite(lufs) and abs(lufs - config.QB_TARGET_LUFS) <= config.QB_LUFS_TOL))
    checks.append((f"no silence > {config.QB_MAX_INNER_SILENCE:.0f} s inside", f"{_fmt(sil)} s",
                   None if sil is None else sil <= config.QB_MAX_INNER_SILENCE))
    return checks


def lenient_would_pass(row: dict) -> bool:
    """Strict recall misses the bar but lenient matching (sound-alike letters) would clear it."""
    st, le = row.get("recall"), row.get("recall_lenient")
    return st is not None and le is not None and st < config.QB_MIN_RECALL <= le


def _rating_cell(r: dict) -> str:
    if r.get("rating") is None:
        return "-"
    parts = [f"{r['rating']:g}"]
    c, o = r.get("rating_clarity"), r.get("rating_overall")
    if c is not None or o is not None:
        parts.append(f"(c{c if c is not None else '-'}/o{o if o is not None else '-'})")
    return " ".join(parts)


def verdict(checks) -> bool:
    return all(ok is not False for _, _, ok in checks) and any(ok for _, _, ok in checks)


def checks_json(checks) -> list[dict]:
    return [{"name": n, "value": v, "ok": ok} for n, v, ok in checks]


def save_verdict(run, stage: str, take: str | None, checks, row: dict | None = None) -> dict:
    """The PASS/FAIL decision, stored in run.json["verdict"]; `runs`, `report` and `pick` read it."""
    row = row or {}
    v = {"stage": stage, "pass": verdict(checks), "take": take, "checks": checks_json(checks),
         "recall_strict": row.get("recall"), "recall_lenient": row.get("recall_lenient"),
         "lenient_would_pass": lenient_would_pass(row) and not verdict(checks),
         "rating": row.get("rating"),
         "at": datetime.now().isoformat(timespec="seconds")}
    run.set_flag("verdict", v)
    return v


def annotate_scores(run, scores: list[dict], instrumental: bool) -> list[dict]:
    """Add the pre-master bar result (bar_pass + checks) to every row, also in scores.json."""
    for r in scores:
        checks = quality_bar(r, instrumental, mastered=False)
        r["bar_pass"], r["checks"] = verdict(checks), checks_json(checks)
    if run.scores_json.exists():
        saved = run.read_json(run.scores_json)
        if isinstance(saved, list):
            by_take = {r["take"]: r for r in scores}
            for r in saved:
                if r.get("take") in by_take:
                    r["bar_pass"], r["checks"] = by_take[r["take"]]["bar_pass"], by_take[r["take"]]["checks"]
            run.write_json(run.scores_json, saved)
    return scores


def generation_section(run) -> list[str]:
    """Per-take generation details from takes/meta.json (local or Colab): time, VRAM, OOM fallbacks."""
    meta = run.read_json(run.takes_dir / "meta.json")
    if not meta:
        return []
    out = ["", "## Generation", ""]
    head = f"- GPU: {meta.get('gpu') or '-'}"
    if meta.get("vram_gb"):
        head += f" ({meta['vram_gb']} GB)"
    if meta.get("vram_peak_gb"):
        head += f" | VRAM peak {meta['vram_peak_gb']:.1f} GB"
    if meta.get("total_seconds"):
        head += f" | total {meta['total_seconds'] / 60:.1f} min"
    out.append(head)
    for t in sorted(meta.get("takes", []) + meta.get("failed", []), key=lambda t: t["index"]):
        name = f"take_{int(t['index']):02d}"
        if t.get("status", "ok") == "ok":
            bits = [t.get("model", ""), f"{t['steps']} steps" if t.get("steps") else "",
                    f"{t['duration']:.0f} s" if t.get("duration") else "",
                    f"{t['seconds']:.0f} s to generate" if t.get("seconds") else "",
                    f"VRAM peak {t['vram_peak_gb']:.1f} GB" if t.get("vram_peak_gb") else ""]
            out.append(f"- {name}: " + ", ".join(b for b in bits if b))
        else:
            out.append(f"- {name}: **FAILED** ({t.get('error', '?')})")
        for f in t.get("fallbacks", []):
            out.append(f"  - OOM fallback: {f}")
    return out


def _bpm_text(run, brief) -> str:
    """The tempo the takes were made at (job.json), e.g. '99 (clarity, from 110)'."""
    job = run.read_json(run.job_file) if run.job_file.exists() else {}
    bpm = job.get("bpm")
    if not bpm:
        return str(brief.effective_bpm)
    if job.get("clarity") and bpm != brief.effective_bpm:
        return f"{bpm} (clarity, from {brief.effective_bpm})"
    return str(bpm)


def write_report(run, scores: list[dict], final: dict | None = None, picked: str | None = None) -> str:
    """scores: rows from score.TakeScore.row(); final: metrics row of the mastered file."""
    brief = run.brief()
    lines = [f"# Run report: {run.name}", "",
             f"- Generated: {datetime.now():%Y-%m-%d %H:%M}",
             f"- Preset: **{brief.preset}** | length: {brief.length} ({brief.target_seconds} s) | vocal: {brief.vocal} | "
             f"bpm: {_bpm_text(run, brief)}"]
    if not brief.instrumental:
        lines.append(f"- For: **{brief.recipient_name}** ({brief.occasion}, {brief.relationship})")
    if run.flag("qa_override"):
        lines.append("- **QA overridden by user** (lyrics approved despite QA errors):")
        lines += [f"  - {e}" for e in run.read_json(run.qa_file).get("errors", [])]
    job = run.read_json(run.job_file)
    if job:
        lines.append(f"- Backend: {job.get('backend')} | model: {job.get('model')} | base seed: {job.get('base_seed')}")
    lines += generation_section(run)
    lines += ["", "## Takes (ranked)", ""]
    if scores and "take" in scores[0] and "total" in scores[0]:
        annotate_scores(run, scores, brief.instrumental)
    if scores:
        hdr = ["take", "you", "total", "seed", "script", "recall strict", "recall lenient", "name", "LUFS", "TP dBTP",
               "max silence s", "dur s", "bar (pre-master)"]
        lines.append("| " + " | ".join(hdr) + " |")
        lines.append("|" + "---|" * len(hdr))
        for r in scores:
            ok = verdict(quality_bar(r, brief.instrumental, mastered=False))
            lines.append("| " + " | ".join([
                r["take"], _rating_cell(r), _fmt(r["total"], 1), _fmt(r.get("seed")), r.get("script") or "-",
                "-" if r.get("recall") is None else f"{r['recall']:.0%}",
                "-" if r.get("recall_lenient") is None else f"{r['recall_lenient']:.0%}", _fmt(r.get("name_heard")),
                _fmt(r.get("lufs"), 1), _fmt(r.get("true_peak"), 1), _fmt(r.get("max_inner_silence"), 1),
                _fmt(r.get("duration"), 1), "PASS" if ok else "FAIL",
            ]) + " |")
        lines += ["", "_Pre-master bar ignores loudness/peak (fixed in post). The bar uses strict recall; "
                  "lenient recall forgives sound-alike letters (ள/ழ/ல, ண/ந/ன, ற/ர, long/short vowels) and is used "
                  "for ranking. \"you\" = your rating from `python -m paattu listen` (rated takes rank first)._"]
    overall = None
    if final and picked:
        take_row = next((r for r in scores if r["take"] == picked), {})
        merged = {**final, "recall": take_row.get("recall"), "name_heard": take_row.get("name_heard")}
        checks = quality_bar(merged, brief.instrumental, mastered=True)
        v = save_verdict(run, "final", picked, checks, take_row)
        overall = v["pass"]
        lines += ["", f"## Final master ({picked})", "", "| check | value | result |", "|---|---|---|"]
        for name, val, ok in checks:
            lines.append(f"| {name} | {val} | {'n/a' if ok is None else ('PASS' if ok else 'FAIL')} |")
        lines += ["", f"## Overall: **{'PASS' if overall else 'FAIL'}**"]
        if v["lenient_would_pass"]:
            lines.append(f"_Would pass with lenient matching ({take_row['recall_lenient']:.0%} lenient vs "
                         f"{take_row['recall']:.0%} strict): the misses are mostly sound-alike letters._")
        files = sorted(p.name for p in run.final_dir.glob("*")) if run.final_dir.exists() else []
        if files:
            lines += ["", "Files in `final/`: " + ", ".join(files)]
    elif scores:
        best = scores[0]
        v = save_verdict(run, "pre-master", best["take"], quality_bar(best, brief.instrumental, mastered=False), best)
        ok = v["pass"]
        lines += ["", f"## Status: best take {best['take']} is **{'PASS' if ok else 'FAIL'}** (pre-master). "
                  f"Run `python -m paattu pick {run.name} <N>` to master."]
        if v["lenient_would_pass"]:
            lines.append(f"_Would pass with lenient matching ({best['recall_lenient']:.0%} lenient vs "
                         f"{best['recall']:.0%} strict)._")
    text = "\n".join(lines) + "\n"
    run.report_file.write_text(text, encoding="utf-8")
    return text


def run_verdict(run) -> dict | None:
    """run.json["verdict"]; for runs made before it existed, re-derived from scores.json (+ the
    mastered final.wav) and saved. None if the run has not been scored."""
    v = run.flag("verdict")
    if v:
        return v
    scores = run.read_json(run.scores_json) if run.scores_json.exists() else []
    if not isinstance(scores, list) or not scores:
        return None
    from .score import ranked  # noqa: PLC0415

    scores = ranked(run, scores)
    try:
        instrumental = run.brief().instrumental
    except Exception:
        return None
    final = run.final_dir / "final.wav"
    picked = run.flag("picked")
    if final.exists():
        from .audio import analyze  # noqa: PLC0415

        take = f"take_{int(picked):02d}" if picked else scores[0]["take"]
        row = next((r for r in scores if r["take"] == take), scores[0])
        merged = {**analyze(final).to_dict(), "recall": row.get("recall"), "name_heard": row.get("name_heard")}
        return save_verdict(run, "final", take, quality_bar(merged, instrumental, mastered=True), row)
    best = scores[0]
    return save_verdict(run, "pre-master", best["take"], quality_bar(best, instrumental, mastered=False), best)


def report_result(run) -> str:
    """PASS/FAIL from run.json's verdict, else lyrics QA status, else '-'."""
    v = run_verdict(run)
    if v:
        res = "PASS" if v["pass"] else "FAIL"
        if not v["pass"] and v.get("lenient_would_pass"):
            res += " (lenient: pass)"
        return res if v["stage"] == "final" else f"{res} (pre-master)"
    qa = run.read_json(run.qa_file)
    if qa:
        if qa.get("ok"):
            return "QA ok"
        return "QA FAIL (overridden)" if run.flag("qa_override") else "QA FAIL"
    return "-"
