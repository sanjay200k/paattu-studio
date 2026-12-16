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


def latest_run() -> Run | None:
    if not config.RUNS_DIR.exists():
        return None
    dirs = sorted(d for d in config.RUNS_DIR.iterdir() if (d / "brief.yaml").exists())
    return Run(dirs[-1]) if dirs else None
