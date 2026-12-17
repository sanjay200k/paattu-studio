"""Past generation timings (model_cache/timings.json) -> ETA before a local generation."""
from __future__ import annotations

import json
import statistics
from datetime import datetime
from pathlib import Path

from . import config

MAX_RECORDS = 300


def timings_path() -> Path:
    return config.model_cache() / "timings.json"


def load(path: Path | None = None) -> list[dict]:
    p = path or timings_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def record_meta(meta: dict, only: set[int] | None = None, path: Path | None = None) -> int:
    """Append the takes made now (and the model load, if one happened) from a takes/meta.json."""
    if not meta:
        return 0
    p = path or timings_path()
    gpu = meta.get("gpu") or ""
    ts = meta.get("generated") or datetime.now().isoformat(timespec="seconds")
    new: list[dict] = []
    load_s = float(meta.get("load_seconds") or 0)
    takes = [t for t in meta.get("takes", []) if not only or int(t["index"]) in only]
    if load_s > 0:
        model = (takes[0].get("model") if takes else "") or meta.get("model_requested", "")
        new.append({"kind": "load", "gpu": gpu, "model": model, "seconds": load_s, "ts": ts})
    for t in takes:
        if t.get("seconds") and t.get("duration"):
            new.append({"kind": "take", "gpu": gpu, "model": t.get("model", ""), "steps": t.get("steps"),
                        "duration": float(t["duration"]), "seconds": float(t["seconds"]), "ts": ts})
    if not new:
        return 0
    data = (load(p) + new)[-MAX_RECORDS:]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return len(new)


def estimate(n_takes: int, duration: float, model: str, steps: int, gpu: str = "", with_load: bool = True,
             records: list[dict] | None = None, recent: int = 20) -> dict | None:
    """Seconds per take from the last `recent` matching takes (same model + steps, and GPU if given):
    takes of a similar length (within 25 %) are used as they are, because on an offloading 4 GB GPU
    the time hardly depends on the length (measured: 30 s -> 135 s, 60 s -> 132 s); without such
    takes, the median seconds per second of music is scaled to `duration`. Plus the median model
    load. None when there is no matching history."""
    recs = records if records is not None else load()
    takes = [r for r in recs if r.get("kind") == "take" and r.get("model") == model and r.get("steps") == steps
             and (not gpu or r.get("gpu") == gpu) and r.get("duration")][-recent:]
    if not takes:
        return None
    similar = [r for r in takes if abs(r["duration"] - duration) <= 0.25 * duration]
    if similar:
        per_take = statistics.median(r["seconds"] for r in similar)
        basis = len(similar)
    else:
        per_take = statistics.median(r["seconds"] / r["duration"] for r in takes) * duration
        basis = len(takes)
    loads = [r["seconds"] for r in recs if r.get("kind") == "load" and r.get("model") == model
             and (not gpu or r.get("gpu") == gpu)][-recent:]
    load_s = statistics.median(loads) if (with_load and loads) else 0.0
    return {"total": load_s + n_takes * per_take, "load": load_s, "per_take": per_take, "n": n_takes,
            "history": basis, "with_load": with_load and bool(loads)}


def eta_text(est: dict | None, server_warm: bool = False) -> str:
    if est is None:
        return "ETA: no timing history for these settings yet (this run will record it)"
    parts = []
    if est["with_load"]:
        parts.append(f"load {est['load'] / 60:.0f}")
    parts.append(f"{est['n']} x {est['per_take'] / 60:.1f} min")
    extra = "; model already loaded by the server" if server_warm else ""
    return (f"ETA ~ {est['total'] / 60:.0f} min ({' + '.join(parts)}, from {est['history']} past take"
            f"{'s' if est['history'] != 1 else ''}{extra})")
