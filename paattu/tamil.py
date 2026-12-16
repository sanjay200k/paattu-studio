"""Tamil text helpers: normalisation, tokenising, syllable (aksharam) counting."""
from __future__ import annotations

import re
import unicodedata

TAMIL_RANGE = (0x0B80, 0x0BFF)
PULLI = "்"  # virama
VOWEL_SIGNS = {chr(c) for c in range(0x0BBE, 0x0BCD)} | {"ௗ"}
ZW = re.compile("[​‌‍﻿]")
PUNCT = re.compile(r"[^\w\s஀-௿]", re.UNICODE)
SECTION_RE = re.compile(r"^\s*\[([^\]]+)\]\s*$")
LATIN_WORD = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")


def is_tamil_char(ch: str) -> bool:
    return TAMIL_RANGE[0] <= ord(ch) <= TAMIL_RANGE[1]


def has_tamil(text: str) -> bool:
    return any(is_tamil_char(c) for c in text)


def normalize(text: str) -> str:
    """NFC, drop zero-width joiners, punctuation and case; collapse whitespace."""
    text = unicodedata.normalize("NFC", text)
    text = ZW.sub("", text)
    text = PUNCT.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


def tokens(text: str) -> list[str]:
    return [t for t in normalize(text).split() if t]


def lyric_lines(text: str) -> list[str]:
    """Sung lines only (no section tags, no blanks, no (stage directions))."""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s or SECTION_RE.match(s) or (s.startswith("(") and s.endswith(")")):
            continue
        out.append(s)
    return out


def syllables_tamil(word: str) -> int:
    """Count aksharams: each base letter (vowel or consonant) not killed by a pulli.

    Consonant + pulli (mei, e.g. க்) is a half-beat and is not counted.
    """
    n = 0
    chars = list(unicodedata.normalize("NFC", word))
    for i, ch in enumerate(chars):
        if not is_tamil_char(ch) or ch in VOWEL_SIGNS or ch == PULLI:
            continue
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if nxt == PULLI:
            continue
        n += 1
    return n


def syllables_latin(word: str) -> int:
    """Approximate syllables in a Tanglish / English word as vowel groups."""
    groups = re.findall(r"[aeiouy]+", word.lower())
    return max(1, len(groups)) if word else 0


def syllables(line: str) -> int:
    total = 0
    for w in line.split():
        if has_tamil(w):
            total += syllables_tamil(w)
        elif LATIN_WORD.search(w):
            total += syllables_latin(w)
    return total


def parse_sections(text: str) -> list[tuple[str, list[str]]]:
    """[(tag, [lines...]), ...] in order. Lines before any tag go under ''."""
    sections: list[tuple[str, list[str]]] = []
    cur_tag: str | None = None
    cur: list[str] = []
    for raw in text.splitlines():
        s = raw.strip()
        m = SECTION_RE.match(s)
        if m:
            if cur_tag is not None or cur:
                sections.append((cur_tag or "", cur))
            cur_tag, cur = m.group(1).strip().lower(), []
        elif s:
            cur.append(s)
    if cur_tag is not None or cur:
        sections.append((cur_tag or "", cur))
    return sections


def latin_words(text: str) -> list[str]:
    return LATIN_WORD.findall(text)
