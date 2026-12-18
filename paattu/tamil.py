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


# --------------------------------------------------------------------------- name transliteration
# Small rule table Latin -> Tamil, used only to *guess* how a recipient name is written in Tamil
# script when the brief has no tamil_name. Each unit has variants (most likely first).
_VOWELS = {  # latin -> (independent vowel, vowel sign)
    "aa": ("ஆ", "ா"), "ee": ("ஈ", "ீ"), "ii": ("ஈ", "ீ"), "oo": ("ஊ", "ூ"), "uu": ("ஊ", "ூ"),
    "ai": ("ஐ", "ை"), "au": ("ஔ", "ௌ"), "ae": ("ஏ", "ே"),
    "a": ("அ", ""), "i": ("இ", "ி"), "u": ("உ", "ு"), "e": ("எ", "ெ"), "o": ("ஒ", "ொ"),
}
_VOWEL_ALT_SIGNS = {"e": ["ே"], "o": ["ோ"]}
_CONS = {  # latin -> consonant variants
    "zh": ["ழ"], "th": ["த"], "dh": ["த"], "sh": ["ஷ", "ச"], "ch": ["ச"], "ng": ["ங"], "nj": ["ஞ"],
    "kh": ["க"], "gh": ["க"], "bh": ["ப"], "ph": ["ப"],
    "k": ["க"], "g": ["க"], "c": ["க"], "q": ["க"], "j": ["ஜ"], "t": ["ட", "த"], "d": ["ட", "த"],
    "n": ["ன", "ண"], "p": ["ப"], "b": ["ப"], "m": ["ம"], "y": ["ய"], "r": ["ர", "ற"],
    "l": ["ல", "ள"], "v": ["வ"], "w": ["வ"], "s": ["ச", "ஸ"], "h": ["ஹ"], "f": ["ப"], "z": ["ஜ"],
}
_MAX_VARIANTS = 256


def _units(word: str) -> list[tuple[str, str]]:
    """Split a lowercase latin word into [('c'|'v', latin), ...] greedily (digraphs first)."""
    out, i = [], 0
    while i < len(word):
        for size in (2, 1):
            chunk = word[i:i + size]
            if len(chunk) != size:
                continue
            if chunk in _VOWELS:
                out.append(("v", chunk)); i += size; break
            if chunk in _CONS:
                out.append(("c", chunk)); i += size; break
        else:
            if word[i] == "x":
                out += [("c", "k"), ("c", "s")]
            i += 1
    # word-final 'y' after a consonant is a vowel (Shanthy -> ி)
    if len(out) >= 2 and out[-1] == ("c", "y") and out[-2][0] == "c":
        out[-1] = ("v", "i")
    return out


def _word_variants(word: str) -> list[str]:
    units = _units(word.lower())
    results = [""]
    for k, (kind, lat) in enumerate(units):
        prev = units[k - 1] if k else None
        nxt = units[k + 1] if k + 1 < len(units) else None
        last = nxt is None
        opts: list[str] = []
        if kind == "v":
            ind, sign = _VOWELS[lat]
            if prev is None or prev[0] == "v":
                opts = [ind]
            else:
                opts = [sign] + _VOWEL_ALT_SIGNS.get(lat, [])
                if lat == "a" and last:
                    opts = ["ா", ""]  # Priya -> பிரியா ; final short a also common
                elif lat == "a" and nxt and nxt[0] == "c" and k + 2 < len(units) and units[k + 2][0] == "c":
                    opts = ["", "ா"]  # Karthik -> கார்த்திக்
        else:
            cons = list(_CONS[lat])
            if lat == "n" and prev is None:
                cons = ["ந"] + cons
            if lat == "d" and prev is None:
                cons = ["த", "ட"]  # Tamil names: Divya -> திவ்யா, Deepa -> தீபா (ட for English names is 2nd)
            if lat in ("th", "t") and prev is not None and prev[0] == "c":
                cons = cons + [c + PULLI + c for c in cons]  # Karthik -> ...ர்த்தி...
            if nxt is not None and nxt[0] == "v":
                opts = cons  # vowel sign follows
            elif prev is None and nxt is not None:  # initial cluster: Priya -> பிரியா / ப்ரியா
                opts = [c + "ி" for c in cons] + [c + "ு" for c in cons] + [c + PULLI for c in cons]
            else:
                opts = [c + PULLI for c in cons]
        results = [r + o for r in results for o in opts][:_MAX_VARIANTS]
    return results


def transliterate_name(latin: str) -> list[str]:
    """Candidate Tamil spellings of a latin name (best guess first). Empty for empty input."""
    words = [w for w in re.findall(r"[A-Za-z]+", latin or "")]
    if not words:
        return []
    combos = [""]
    for w in words:
        combos = [(c + " " + v).strip() for c in combos for v in _word_variants(w)][:_MAX_VARIANTS]
    try:  # optional, better for some names; not a hard dependency
        from indic_transliteration import sanscript  # noqa: PLC0415

        extra = sanscript.transliterate(latin.lower(), sanscript.ITRANS, sanscript.TAMIL).strip()
        if extra and extra not in combos:
            combos.append(extra)
    except Exception:
        pass
    return combos


# --------------------------------------------------------------------------- Tamil -> Latin (scoring Tanglish)
# Romanises Tamil script the way people type Tanglish (aa, ee, oo, zh, th...), so whisper's Tamil
# transcript can be compared with Tanglish lyrics. Both sides then go through phonetic_key().
_R_VOWELS = {"அ": "a", "ஆ": "aa", "இ": "i", "ஈ": "ee", "உ": "u", "ஊ": "oo", "எ": "e", "ஏ": "e",
             "ஐ": "ai", "ஒ": "o", "ஓ": "o", "ஔ": "au", "ஃ": "h"}
_R_SIGNS = {"ா": "aa", "ி": "i", "ீ": "ee", "ு": "u", "ூ": "oo", "ெ": "e", "ே": "e", "ை": "ai",
            "ொ": "o", "ோ": "o", "ௌ": "au", "ௗ": "au"}
_R_CONS = {"க": "k", "ங": "ng", "ச": "s", "ஞ": "nj", "ட": "d", "ண": "n", "த": "th", "ந": "n",
           "ப": "p", "ம": "m", "ய": "y", "ர": "r", "ல": "l", "வ": "v", "ழ": "zh", "ள": "l", "ற": "r",
           "ன": "n", "ஜ": "j", "ஷ": "sh", "ஸ": "s", "ஹ": "h"}


def romanize(text: str) -> str:
    """Tamil script -> Tanglish-style Latin (non-Tamil characters are kept)."""
    chars = list(unicodedata.normalize("NFC", text))
    out: list[str] = []
    for i, ch in enumerate(chars):
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if ch in _R_CONS:
            out.append(_R_CONS[ch])
            if nxt != PULLI and nxt not in _R_SIGNS:
                out.append("a")  # inherent vowel
        elif ch in _R_SIGNS:
            out.append(_R_SIGNS[ch])
        elif ch in _R_VOWELS:
            out.append(_R_VOWELS[ch])
        elif ch == PULLI or ZW.match(ch):
            continue
        else:
            out.append(ch)
    return "".join(out)


_KEY_DIGRAPHS = (("zh", "l"), ("th", "t"), ("dh", "t"), ("ch", "s"), ("sh", "s"), ("ph", "p"),
                 ("kh", "k"), ("gh", "k"), ("bh", "p"))
_KEY_LETTERS = str.maketrans({"g": "k", "d": "t", "b": "p", "w": "v", "c": "k", "q": "k", "z": "s",
                              "f": "p", "x": "k"})


def phonetic_key(word: str) -> str:
    """Rough sound key for Latin text: voiced/unvoiced pairs merged, digraphs simplified,
    repeated letters collapsed (aa -> a). Used only for fuzzy matching, never shown."""
    w = re.sub(r"[^a-z]", "", word.lower())
    for a, b in _KEY_DIGRAPHS:
        w = w.replace(a, b)
    w = w.translate(_KEY_LETTERS)
    return re.sub(r"(.)\1+", r"\1", w)


def latin_keys(text: str) -> list[str]:
    """Tokens of any-script text as phonetic keys (Tamil script is romanised first)."""
    return [k for k in (phonetic_key(romanize(t)) for t in tokens(text)) if k]


# --------------------------------------------------------------------------- lenient matching
# Sounds a singer (or whisper) easily swaps. Lenient recall folds each group to one letter
# before comparing, so "சூர்யின்" vs "சூரியன்" or "வாழ்க" vs "வால்க" still count as heard.
# The PASS/FAIL bar keeps using strict recall; lenient is used for ranking and shown beside it.
LENIENT_MAP = {
    # l-sounds: ள (retroflex), ழ (zh) -> ல
    "ள": "ல", "ழ": "ல",
    # n-sounds: ண (retroflex), ந (dental) -> ன
    "ண": "ன", "ந": "ன",
    # r-sounds: ற (trilled) -> ர
    "ற": "ர",
    # long vowels -> short (independent vowels)
    "ஆ": "அ", "ஈ": "இ", "ஊ": "உ", "ஏ": "எ", "ஓ": "ஒ",
    # long vowel signs -> short signs; ா (aa) is dropped (= inherent short a)
    "ா": "", "ீ": "ி", "ூ": "ு", "ே": "ெ", "ோ": "ொ",
}
_LENIENT_TABLE = str.maketrans(LENIENT_MAP)


def lenient(text: str) -> str:
    """Fold sound-alike Tamil letters (see LENIENT_MAP) for lenient matching."""
    return unicodedata.normalize("NFC", text).translate(_LENIENT_TABLE)
