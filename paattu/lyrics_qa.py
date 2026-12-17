"""Lyrics QA: hard errors fail loudly, warnings are reported."""
from __future__ import annotations

import re
import statistics
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import config, tamil
from .presets import SECTION_TAGS

CHORUS_TAGS = {"chorus"}
NO_LYRIC_SECTIONS = {"intro", "inst"}
MAX_LINE_SYLLABLES = 10  # longer lines get rushed and mumbled by the music model
SHORT_MAX_LYRIC_SECTIONS = 3  # short song: verse, chorus, outro


class LyricsQAError(ValueError):
    pass


@dataclass
class QAReport:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors

    def raise_on_errors(self) -> None:
        if self.errors:
            raise LyricsQAError("Lyrics QA failed:\n  - " + "\n  - ".join(self.errors))

    def to_dict(self) -> dict:
        return asdict(self) | {"ok": self.ok}


def load_phrases(path: Path) -> list[str]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            out.append(tamil.normalize(s))
    return out


def count_name(lines: list[str], names: list[str]) -> int:
    text = tamil.normalize(" ".join(lines))
    total = 0
    for n in names:
        n = tamil.normalize(n)
        if not n:
            continue
        if tamil.has_tamil(n):
            total += text.count(n)
        else:
            total += len(re.findall(rf"(?<![a-z]){re.escape(n)}", text))
    return total


def check_sections(text: str, label: str, report: QAReport, expected: list[str] | None) -> list[tuple[str, list[str]]]:
    sections = tamil.parse_sections(text)
    if not sections:
        report.errors.append(f"{label}: no lyrics found")
        return sections
    for tag, lines in sections:
        if tag == "":
            report.errors.append(f"{label}: {len(lines)} line(s) before the first section tag")
        elif tag not in SECTION_TAGS:
            report.errors.append(f"{label}: invalid section tag [{tag}] (allowed: {', '.join(sorted(SECTION_TAGS))})")
        elif tag not in NO_LYRIC_SECTIONS and not lines:
            report.warnings.append(f"{label}: [{tag}] has no lines")
    tags = [t for t, _ in sections]
    if not any(t in CHORUS_TAGS for t in tags):
        report.errors.append(f"{label}: no [chorus] section")
    if expected and tags != expected:
        msg = f"{label}: structure {tags} differs from preset {expected}"
        if expected[0] == "intro" and "intro" not in tags:
            msg += " (an instrumental [intro] will be added at generation)"
        report.warnings.append(msg)
    return sections


def _outlier_lines(lines: list[str], counts: list[int]) -> list[tuple[int, str]]:
    if len(lines) <= 2:
        return list(zip(counts, lines))
    med = statistics.median(counts)
    out = [(c, l) for c, l in zip(counts, lines) if abs(c - med) >= 2]
    if not out:
        lo, hi = counts.index(min(counts)), counts.index(max(counts))
        out = [(counts[lo], lines[lo]), (counts[hi], lines[hi])]
    return out


def line_balance(sections: list[tuple[str, list[str]]], label: str, report: QAReport,
                 max_spread: int = 4, max_cv: float = 0.25) -> dict:
    stats = {}
    for i, (tag, lines) in enumerate(sections):
        if len(lines) < 2:
            continue
        counts = [tamil.syllables(l) for l in lines]
        spread = max(counts) - min(counts)
        mean = statistics.mean(counts)
        cv = statistics.pstdev(counts) / mean if mean else 0
        stats[f"{i}:{tag}"] = counts
        if spread > max_spread or cv > max_cv:
            detail = "".join(f"\n      ({c:>2}) {l}" for c, l in _outlier_lines(lines, counts))
            report.warnings.append(f"{label}: [{tag}] #{i + 1} uneven syllables {counts} (spread {spread}); fix:{detail}")
    return stats


def english_ratio(text: str, allow: set[str], extra_allowed: set[str]) -> tuple[float, list[str]]:
    words = [w for l in tamil.lyric_lines(text) for w in l.split()]
    if not words:
        return 0.0, []
    eng = [w for w in tamil.latin_words(" ".join(words))
           if w.lower() not in allow and w.lower() not in extra_allowed]
    return len(eng) / len(words), eng


def run_qa(
    tamil_text: str,
    tanglish_text: str,
    name: str,
    tamil_name: str = "",
    expected_structure: list[str] | None = None,
    language: str = "both",
    english_threshold: float = 0.15,
    min_name_in_chorus: int = 2,
    banned_path: Path | None = None,
    allowlist_path: Path | None = None,
    name_tamil_llm: str = "",
    name_tamil: str = "",  # backwards-compatible alias of name_tamil_llm
    length: str | None = None,
) -> QAReport:
    """tamil_name: from the brief (explicit -> missing name is an error).
    name_tamil_llm: what the lyricist said the Tamil spelling is (guess -> missing name is a warning)."""
    rep = QAReport()
    banned = load_phrases(banned_path or config.DATA_DIR / "banned_phrases.txt")
    allow = set(load_phrases(allowlist_path or config.DATA_DIR / "english_allowlist.txt"))
    name_parts = {p.lower() for p in re.findall(r"[A-Za-z]+", name)}
    name_tamil_llm = name_tamil_llm or name_tamil
    if tamil_name:
        ta_names, ta_strict = [tamil_name, name], True
    else:
        ta_names = [n for n in [name_tamil_llm, name, *tamil.transliterate_name(name)] if n]
        ta_strict = False

    has_ta, has_tl = bool(tamil_text.strip()), bool(tanglish_text.strip())
    need_ta = language in ("tamil", "both")
    need_tl = language in ("tanglish", "both")
    if has_ta and not tamil.has_tamil(tamil_text):
        rep.errors.append("tamil: lyrics contain no Tamil script")

    for label, text, needed, other in (("tamil", tamil_text, need_ta, has_tl), ("tanglish", tanglish_text, need_tl, has_ta)):
        if not text.strip():
            if needed and not other:
                rep.errors.append(f"{label}: empty")
            else:
                rep.warnings.append(f"{label}: empty (generation uses the other script)" if other else f"{label}: empty")
            continue
        sections = check_sections(text, label, rep, expected_structure)
        names, strict, shown = (ta_names, ta_strict, tamil_name or name) if label == "tamil" else ([name], True, name)
        for i, (tag, lines) in enumerate(sections):
            if tag in CHORUS_TAGS:
                c = count_name(lines, names)
                if c < min_name_in_chorus:
                    msg = f"{label}: [chorus] #{i + 1} mentions '{shown}' {c}x (need >= {min_name_in_chorus})"
                    if strict:
                        rep.errors.append(msg)
                    else:
                        rep.warnings.append(msg + "; add tamil_name (name in Tamil script) to the brief so QA can check it")
        rep.stats[f"{label}_syllables"] = line_balance(sections, label, rep)
        norm = tamil.normalize(text)
        for phrase in banned:
            if phrase and phrase in norm:
                rep.errors.append(f"{label}: banned phrase found: '{phrase}'")

    # Singability: long lines and (for short songs) too many sections. Checked on the script that
    # is sung by default: Tamil when present, else Tanglish.
    sung_label, sung = ("tamil", tamil_text) if has_ta else ("tanglish", tanglish_text)
    if sung.strip():
        sung_sections = tamil.parse_sections(sung)
        long_lines = [(tamil.syllables(l), l) for t, ls in sung_sections if t not in NO_LYRIC_SECTIONS
                      for l in ls if tamil.syllables(l) > MAX_LINE_SYLLABLES]
        if long_lines:
            detail = "".join(f"\n      ({c:>2}) {l}" for c, l in long_lines[:8])
            rep.warnings.append(f"{sung_label}: {len(long_lines)} line(s) over {MAX_LINE_SYLLABLES} syllables "
                                f"(hard to sing clearly; aim for 6-9); fix:{detail}")
        lyric_sections = [t for t, _ in sung_sections if t and t not in NO_LYRIC_SECTIONS]
        if length == "short" and len(lyric_sections) > SHORT_MAX_LYRIC_SECTIONS:
            rep.warnings.append(f"{sung_label}: too many sections for a short song ({len(lyric_sections)} lyric "
                                f"sections: {', '.join(lyric_sections)}; use verse, chorus, outro)")

    # English words in Tamil-script lyrics (Latin tokens that aren't the name / allowlisted)
    if tamil_text.strip():
        ratio, eng = english_ratio(tamil_text, allow, name_parts)
        rep.stats["english_ratio"] = round(ratio, 3)
        if ratio > english_threshold:
            rep.errors.append(f"tamil: {ratio:.0%} English words (> {english_threshold:.0%}): {sorted(set(eng))[:12]}")
        elif eng:
            rep.warnings.append(f"tamil: English words present: {sorted(set(eng))[:12]}")

    # Tamil and Tanglish should correspond section-by-section
    if tamil_text.strip() and tanglish_text.strip():
        a = [(t, len(l)) for t, l in tamil.parse_sections(tamil_text)]
        b = [(t, len(l)) for t, l in tamil.parse_sections(tanglish_text)]
        if a != b:
            rep.warnings.append("tamil and tanglish versions differ in sections or line counts")
    return rep


def qa_run(run, brief=None) -> QAReport:  # run: runs.Run
    brief = brief or run.brief()
    rep = run_qa(
        run.lyrics_ta.read_text(encoding="utf-8") if run.lyrics_ta.exists() else "",
        run.lyrics_tanglish.read_text(encoding="utf-8") if run.lyrics_tanglish.exists() else "",
        name=brief.recipient_name,
        tamil_name=brief.tamil_name,
        name_tamil_llm=run.lyrics_name_tamil(),
        expected_structure=brief.structure,
        language=brief.language,
        length=brief.length,
    )
    run.write_json(run.qa_file, rep.to_dict())
    return rep
