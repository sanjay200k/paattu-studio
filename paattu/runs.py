"""Run folders: runs/<timestamp>_<slug>/ with brief, lyrics, job, takes, final outputs."""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from . import config
from .brief import Brief, load_brief, save_brief

STAGES = ["lyrics", "approved", "generate", "score", "pick"]


@dataclass
class Run:
    path: Path

    # files
    @property
    def brief_file(self) -> Path: return self.path / "brief.yaml"
    @property
    def lyrics_ta(self) -> Path: return self.path / "lyrics.ta.txt"
    @property
    def lyrics_tanglish(self) -> Path: return self.path / "lyrics.tanglish.txt"
    @property
    def lyrics_meta(self) -> Path: return self.path / "lyrics.json"
    @property
    def qa_file(self) -> Path: return self.path / "qa.json"
    @property
    def job_file(self) -> Path: return self.path / "job.json"
    @property
    def takes_dir(self) -> Path: return self.path / "takes"
    @property
    def scores_csv(self) -> Path: return self.path / "scores.csv"
    @property
    def scores_json(self) -> Path: return self.path / "scores.json"
    @property
    def final_dir(self) -> Path: return self.path / "final"
    @property
    def report_file(self) -> Path: return self.path / "report.md"
    @property
    def run_json(self) -> Path: return self.path / "run.json"

    @property
    def name(self) -> str:
        return self.path.name

    def brief(self) -> Brief:
        return load_brief(self.brief_file)

    def takes(self) -> list[Path]:
        return sorted(self.takes_dir.glob("take_*.wav"))

    def take(self, n: int) -> Path:
        p = self.takes_dir / f"take_{n:02d}.wav"
        if not p.exists():
            raise FileNotFoundError(f"{p} not found. Takes: {[t.name for t in self.takes()]}")
        return p

    def read_json(self, p: Path) -> dict[str, Any]:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def write_json(self, p: Path, data: Any) -> Path:
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return p

    def lyrics_name_tamil(self) -> str:
        return self.read_json(self.lyrics_meta).get("name_tamil", "")

    def missing_takes(self) -> list[int]:
        """Take indices in job.json that have no wav yet (a batch stopped part-way)."""
        job = self.read_json(self.job_file) if self.job_file.exists() else {}
        return [int(t["index"]) for t in job.get("takes", [])
                if not (self.takes_dir / f"take_{int(t['index']):02d}.wav").exists()]

    # outputs that belong to one set of takes; archived before new takes are generated
    OUTPUT_GLOBS = ("takes/take_*.wav", "takes/meta.json", "transcripts", "scores.csv", "scores.json",
                    "final", "report.md", "lyric_timing.json")

    def archive_outputs(self, replace: bool = False) -> Path | None:
        """Move existing takes, transcripts, scores, final/ and report into archive/<timestamp>/
        (replace=True deletes them instead). Returns the archive folder, or None if nothing existed."""
        found = [f for g in self.OUTPUT_GLOBS for f in sorted(self.path.glob(g))]
        if not found:
            return None
        dest = None
        if not replace:
            dest = self.path / "archive" / datetime.now().strftime("%Y%m%d-%H%M%S")
            i = 1
            while dest.exists():
                i += 1
                dest = dest.with_name(f"{dest.name.split('_')[0]}_{i}")
            dest.mkdir(parents=True)
        for f in found:
            if replace:
                shutil.rmtree(f) if f.is_dir() else f.unlink()
                continue
            target = dest / f.relative_to(self.path)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(target))
        st = self.state()
        st.pop("verdict", None)
        st.pop("ratings", None)
        st.pop("picked", None)
        self._save_state(st)
        return dest

    def has_lyrics(self) -> bool:
        return any(p.exists() and p.read_text(encoding="utf-8").strip() for p in (self.lyrics_ta, self.lyrics_tanglish))

    # ----------------------------------------------------------------- stage tracking (run.json)
    def state(self) -> dict[str, Any]:
        return self.read_json(self.run_json)

    def _save_state(self, st: dict) -> None:
        self.write_json(self.run_json, st)

    def mark_stage(self, stage: str) -> None:
        st = self.state()
        st.setdefault("stages", {})[stage] = datetime.now().isoformat(timespec="seconds")
        self._save_state(st)

    def unmark_stages_from(self, stage: str) -> None:
        """Forget `stage` and every later stage (e.g. lyrics were regenerated)."""
        st = self.state()
        later = STAGES[STAGES.index(stage):]
        st["stages"] = {k: v for k, v in st.get("stages", {}).items() if k not in later}
        self._save_state(st)

    def set_flag(self, key: str, value: Any) -> None:
        st = self.state()
        st[key] = value
        self._save_state(st)

    def flag(self, key: str, default: Any = None) -> Any:
        return self.state().get(key, default)

    def completed_stages(self) -> list[str]:
        """Stages marked in run.json, plus stages inferred from files (runs made before run.json)."""
        marked = set(self.state().get("stages", {}))
        instrumental = False
        try:
            instrumental = self.brief().instrumental
        except Exception:
            pass
        if instrumental or self.has_lyrics():
            marked.add("lyrics")
        if instrumental:
            marked.add("approved")
        n_job = len(self.read_json(self.job_file).get("takes", [])) if self.job_file.exists() else 0
        if self.takes() and len(self.takes()) >= max(n_job, 1):
            marked.add("generate")
        if self.scores_json.exists():
            marked.add("score")
        if (self.final_dir / "final.wav").exists():
            marked.add("pick")
        return [s for s in STAGES if s in marked]

    def last_stage(self) -> str:
        done = self.completed_stages()
        return done[-1] if done else "created"

    def next_stage(self) -> str | None:
        done = set(self.completed_stages())
        return next((s for s in STAGES if s not in done), None)


def create_run(brief: Brief, brief_src: Path | None = None, root: Path | None = None) -> Run:
    root = root or config.RUNS_DIR
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = root / f"{stamp}_{brief.slug}"
    i = 1
    while path.exists():
        i += 1
        path = root / f"{stamp}_{brief.slug}-{i}"
    path.mkdir(parents=True)
    run = Run(path)
    save_brief(brief, run.brief_file)
    if brief_src and brief_src.exists():
        shutil.copy2(brief_src, path / "brief.source.yaml")
    return run


def open_run(path: str | Path) -> Run:
    p = Path(path)
    if not p.exists():
        cand = config.RUNS_DIR / str(path)
        if cand.exists():
            p = cand
        else:  # allow a unique prefix / suffix match like "priya"
            matches = [d for d in config.RUNS_DIR.iterdir() if d.is_dir() and str(path) in d.name] if config.RUNS_DIR.exists() else []
            if len(matches) == 1:
                p = matches[0]
            else:
                raise FileNotFoundError(f"run '{path}' not found" + (f"; ambiguous: {[m.name for m in matches]}" if matches else ""))
    if not (p / "brief.yaml").exists():
        raise FileNotFoundError(f"{p} is not a run folder (no brief.yaml)")
    return Run(p)


def list_runs() -> list[Run]:
    """All run folders, oldest first (names start with a timestamp)."""
    if not config.RUNS_DIR.exists():
        return []
    return [Run(d) for d in sorted(config.RUNS_DIR.iterdir()) if (d / "brief.yaml").exists()]


def latest_run() -> Run | None:
    runs = list_runs()
    return runs[-1] if runs else None


def quote_path(p: Path | str) -> str:
    """A path ready to paste into a terminal (quoted when it has spaces)."""
    s = str(p)
    return f'"{s}"' if (" " in s and not s.startswith('"')) else s


def short_ref(run: Run) -> str:
    """Shortest name that `open_run` resolves back to this run: the time part of the folder name
    (e.g. 123731), else the full folder name, else the quoted path (run outside runs/)."""
    name = run.name
    cands = []
    parts = name.split("_", 1)[0].split("-")
    if len(parts) == 2 and parts[1].isdigit():
        cands.append(parts[1])
    cands.append(name)
    for c in cands:
        try:
            if open_run(c).path.resolve() == run.path.resolve():
                return c
        except (FileNotFoundError, OSError):
            continue
    return quote_path(run.path)
