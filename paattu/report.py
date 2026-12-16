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


def verdict(checks) -> bool:
    return all(ok is not False for _, _, ok in checks) and any(ok for _, _, ok in checks)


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


def write_report(run, scores: list[dict], final: dict | None = None, picked: str | None = None) -> str:
    """scores: rows from score.TakeScore.row(); final: metrics row of the mastered file."""
    brief = run.brief()
    lines = [f"# Run report: {run.name}", "",
             f"- Generated: {datetime.now():%Y-%m-%d %H:%M}",
             f"- Preset: **{brief.preset}** | length: {brief.length} ({brief.target_seconds} s) | vocal: {brief.vocal} | bpm: {brief.effective_bpm}"]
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
    if scores:
        hdr = ["take", "total", "seed", "script", "recall", "name", "LUFS", "TP dBTP", "max silence s", "dur s", "bar (pre-master)"]
        lines.append("| " + " | ".join(hdr) + " |")
        lines.append("|" + "---|" * len(hdr))
        for r in scores:
            ok = verdict(quality_bar(r, brief.instrumental, mastered=False))
            lines.append("| " + " | ".join([
                r["take"], _fmt(r["total"], 1), _fmt(r.get("seed")), r.get("script") or "-",
                "-" if r.get("recall") is None else f"{r['recall']:.0%}", _fmt(r.get("name_heard")),
                _fmt(r.get("lufs"), 1), _fmt(r.get("true_peak"), 1), _fmt(r.get("max_inner_silence"), 1),
                _fmt(r.get("duration"), 1), "PASS" if ok else "FAIL",
            ]) + " |")
        lines += ["", "_Pre-master bar ignores loudness/peak (fixed in post)._"]
    overall = None
    if final and picked:
        take_row = next((r for r in scores if r["take"] == picked), {})
        merged = {**final, "recall": take_row.get("recall"), "name_heard": take_row.get("name_heard")}
        checks = quality_bar(merged, brief.instrumental, mastered=True)
        overall = verdict(checks)
        lines += ["", f"## Final master ({picked})", "", "| check | value | result |", "|---|---|---|"]
        for name, val, ok in checks:
            lines.append(f"| {name} | {val} | {'n/a' if ok is None else ('PASS' if ok else 'FAIL')} |")
        lines += ["", f"## Overall: **{'PASS' if overall else 'FAIL'}**"]
        files = sorted(p.name for p in run.final_dir.glob("*")) if run.final_dir.exists() else []
        if files:
            lines += ["", "Files in `final/`: " + ", ".join(files)]
    elif scores:
        best = scores[0]
        ok = verdict(quality_bar(best, brief.instrumental, mastered=False))
        lines += ["", f"## Status: best take {best['take']} is **{'PASS' if ok else 'FAIL'}** (pre-master). "
                  f"Run `python -m paattu pick {run.name} <N>` to master."]
    text = "\n".join(lines) + "\n"
    run.report_file.write_text(text, encoding="utf-8")
    return text


def report_result(run) -> str:
    """PASS/FAIL from report.md, else lyrics QA status, else '-'."""
    if run.report_file.exists():
        text = run.report_file.read_text(encoding="utf-8")
        if "Overall: **PASS**" in text:
            return "PASS"
        if "Overall: **FAIL**" in text:
            return "FAIL"
        if "is **PASS** (pre-master)" in text:
            return "PASS (pre-master)"
        if "is **FAIL** (pre-master)" in text:
            return "FAIL (pre-master)"
    qa = run.read_json(run.qa_file)
    if qa:
        if qa.get("ok"):
            return "QA ok"
        return "QA FAIL (overridden)" if run.flag("qa_override") else "QA FAIL"
    return "-"
