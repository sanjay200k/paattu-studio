"""Lyrics generation with a pluggable free LLM backend.

Backends (first available wins, override with LYRICS_BACKEND):
  gemini  - Google Gemini free tier (GEMINI_API_KEY)
  groq    - Groq free tier (GROQ_API_KEY)
  ollama  - local Ollama server (OLLAMA_HOST)
  manual  - writes prompt.txt; you paste the chatbot reply into response.txt
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import httpx

from . import config
from .brief import Brief

TIMEOUT = httpx.Timeout(120.0, connect=10.0)
LINES_PER_SECTION = {"verse": 4, "pre-chorus": 2, "chorus": 4, "bridge": 4, "outro": 2}
NO_LYRIC_SECTIONS = {"intro", "inst"}


@dataclass
class Lyrics:
    tamil: str
    tanglish: str
    name_tamil: str = ""
    title: str = ""
    backend: str = ""
    raw: str = field(default="", repr=False)


class LyricsBackendError(RuntimeError):
    pass


# --------------------------------------------------------------------------- prompt
SHORT_RULES = """
SHORT SONG (about 60 seconds) - extra rules, they win over the rules above:
- Only these lyric sections: 1 [verse], 1 [chorus], 1 short [outro]. Never add a second verse or chorus.
- 4 lines in the verse, 4 lines in the chorus, 2 lines in the outro.
- 6 to 9 syllables in every line. Short lines are sung more clearly.
- Everyday spoken Tamil, the way friends talk at home. No written/literary Tamil.
- In the Tamil-script version, write any English word in Tamil letters (ஹேப்பி பர்த்டே, not Happy birthday).
- In the chorus, put the name "{name}" at the START or the END of the line, never in the middle.
"""
def few_shot_example(brief: Brief) -> str:
    """Use the old templates/lyrics/*.txt as a style sample (structure + tone only)."""
    mapping = {"birthday": "birthday", "love": "love", "family": "family", "creator_intro": "creator"}
    name = mapping.get(brief.preset)
    p = config.TEMPLATES_DIR / "lyrics" / f"{name}.txt" if name else None
    if p and p.exists():
        return p.read_text(encoding="utf-8").strip()
    return ""


def build_prompt(brief: Brief) -> str:
    structure = brief.structure
    plan = []
    for tag in structure:
        if tag in NO_LYRIC_SECTIONS:
            plan.append(f"[{tag}]  (tag only, no lines - instrumental)")
        else:
            n = 2 if brief.length == "intro" else LINES_PER_SECTION.get(tag, 4)
            plan.append(f"[{tag}]  ({n} lines)")
    sing_lang = {
        "tamil": "pure spoken Tamil",
        "tanglish": "spoken Tamil written in English letters (Tanglish), light English allowed",
        "both": "spoken Tamil with at most a few common English words",
    }[brief.language]
    sample = few_shot_example(brief)
    sample_block = (
        "\nSTYLE SAMPLE (tone and simplicity only - do NOT reuse its lines):\n" + sample + "\n" if sample else ""
    )
    short_block = SHORT_RULES.format(name=brief.recipient_name) if brief.length == "short" else ""
    memories = "\n".join(f"  {i}. {m}" for i, m in enumerate(brief.memories, 1))
    ta_name = f"; in Tamil script write it exactly as {brief.tamil_name}" if brief.tamil_name else ""
    return f"""You are a Tamil lyricist writing an ORIGINAL song for a paying customer.

BRIEF
- Recipient name: {brief.recipient_name} (pronounced: {brief.pronunciation}{ta_name})
- Occasion: {brief.occasion}
- Relationship to the buyer: {brief.relationship}
- Mood: {brief.mood}
- Music style: {brief.preset_obj.style_tags}, {brief.effective_bpm} bpm
- Language: {sing_lang}
- Memories to use in the verses:
{memories}

STRUCTURE (use exactly these section tags, in this order, each on its own line):
{chr(10).join(plan)}

RULES
1. Simple, natural, everyday spoken Tamil. No heavy literary/centamil words.
2. The recipient name "{brief.recipient_name}" must appear at least TWICE in EVERY [chorus].
3. Put the memories into the verses (one memory per verse is fine), concretely.
4. 100% original. Never quote or paraphrase any film song, album song or famous lyric.
5. Section tags exactly as shown: [verse], [chorus], [bridge], [outro], [intro], [inst]. No other tags, no numbering like [verse 1].
6. Lines within a section should have an equal (or nearly equal, +-1) number of syllables so they sing evenly. Keep lines short: 6-9 syllables (aksharams).
7. Chorus must be catchy and repeatable. No stage directions, no emojis, no translations in brackets.
8. Return BOTH versions with identical sections and line-by-line correspondence:
   - "tamil": Tamil script
   - "tanglish": the same lyrics in Tanglish (romanised Tamil, as people type on WhatsApp)
{short_block}{sample_block}
OUTPUT: only a JSON object, no markdown fences, with keys:
{{"title": "...", "name_tamil": "<recipient name in Tamil script>", "tamil": "<full lyrics with \\n line breaks>", "tanglish": "<full lyrics with \\n line breaks>"}}
"""


# --------------------------------------------------------------------------- parsing
RESPONSE_TEMPLATE = """\
# Paste the chatbot reply below these comment lines. Lines starting with # are ignored.
# Any ONE of these formats works:
#
# (a) JSON:
#     {"tamil": "[verse]\\n...", "tanglish": "[verse]\\n..."}
#
# (b) Plain text, Tamil script first, then a line === TANGLISH ===, then the Tanglish:
#     [verse]
#     காலை சூரியன் உனக்காக உதிச்சு
#     [chorus]
#     ஹேப்பி பர்த்டே பிரியா, பிரியா
#     === TANGLISH ===
#     [verse]
#     Kaalai sooriyan unakkaaga udhichchu
#     [chorus]
#     Happy birthday Priya, Priya
#
# (c) Only Tamil script, or only Tanglish: the script is detected automatically and the
#     song is generated from what you give.
#
# You can also skip this file and edit lyrics.ta.txt / lyrics.tanglish.txt directly,
# then press r at the approval prompt to re-check.
"""

TANGLISH_SPLIT = re.compile(r"^\s*=+\s*tanglish\s*=+\s*$", re.IGNORECASE | re.MULTILINE)
TAMIL_HEADER = re.compile(r"^\s*=+\s*tamil\s*=+\s*$", re.IGNORECASE | re.MULTILINE)


def strip_comments(text: str) -> str:
    return "\n".join(l for l in text.replace("\r\n", "\n").splitlines() if not l.lstrip().startswith("#"))


def has_content(text: str) -> bool:
    """True if response text has anything besides # comment lines and whitespace."""
    return bool(strip_comments(text).strip())


# Signs that response.txt holds the wrong thing: our own prompt, or text copied from a terminal.
_JUNK_SIGNS = [
    (re.compile(r"You are a Tamil lyricist", re.IGNORECASE), "the prompt (prompt.txt), not the chatbot's reply"),
    (re.compile(r"^\s*(RULES|BRIEF)\s*$|^STRUCTURE \(use exactly", re.MULTILINE), "the prompt (prompt.txt), not the chatbot's reply"),
    (re.compile(r"^OUTPUT: only a JSON", re.MULTILINE), "the prompt (prompt.txt), not the chatbot's reply"),
    (re.compile(r"^\s*PS [A-Za-z]:\\", re.MULTILINE), "text copied from the PowerShell terminal"),
    (re.compile(r"^\s*[A-Za-z]:\\[^\n]*>", re.MULTILINE), "text copied from a terminal"),
    (re.compile(r"python -m paattu|Traceback \(most recent call last\)"), "text copied from the terminal"),
]


def pasted_junk(text: str) -> str:
    """'' if the text may be lyrics; else a plain explanation of what was pasted by mistake."""
    body = strip_comments(text)
    for rx, what in _JUNK_SIGNS:
        if rx.search(body):
            return (f"response.txt contains {what}. Delete everything below the # lines, then paste ONLY "
                    "the chatbot's reply (the lyrics with [verse]/[chorus] tags, or its JSON) and save.")
    return ""


def detect_script(text: str) -> str:
    """'tamil' if most letters are Tamil script, 'tanglish' if Latin, '' if no letters."""
    from .tamil import is_tamil_char  # noqa: PLC0415

    ta = sum(1 for c in text if is_tamil_char(c))
    lat = sum(1 for c in text if c.isascii() and c.isalpha())
    # section tags like [verse] are Latin in both scripts; don't count them
    lat -= sum(len(m) for m in re.findall(r"\[([a-zA-Z -]+)\]", text))
    if ta == 0 and lat <= 0:
        return ""
    return "tamil" if ta > max(lat, 0) else "tanglish"


def parse_response(text: str) -> dict:
    """-> {"tamil": str, "tanglish": str, ...}; one of the two may be empty (never both)."""
    t = strip_comments(text).strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.IGNORECASE | re.MULTILINE).strip()
    if not t:
        raise LyricsBackendError("response is empty")
    junk = pasted_junk(t)
    if junk:
        raise LyricsBackendError(junk)
    m = re.search(r"\{.*\}", t, flags=re.DOTALL)
    if m:
        try:
            data = json.loads(m.group(0))
            if isinstance(data, dict) and ("tamil" in data or "tanglish" in data):
                data["tamil"] = str(data.get("tamil") or "")
                data["tanglish"] = str(data.get("tanglish") or "")
                if data["tamil"].strip() or data["tanglish"].strip():
                    return data
        except json.JSONDecodeError:
            pass
    # (b) "=== TANGLISH ===" separator, Tamil first
    parts = TANGLISH_SPLIT.split(t, maxsplit=1)
    if len(parts) == 2:
        return {"tamil": TAMIL_HEADER.sub("", parts[0]).strip(), "tanglish": parts[1].strip()}
    # legacy: "TAMIL:" ... "TANGLISH:" blocks
    m2 = re.search(r"tamil\s*:?\s*\n(.*?)\n\s*tanglish\s*:?\s*\n(.*)", t, flags=re.IGNORECASE | re.DOTALL)
    if m2:
        return {"tamil": m2.group(1).strip(), "tanglish": m2.group(2).strip()}
    # (c) a single block: detect the script
    body = TAMIL_HEADER.sub("", t).strip()
    looks_like_lyrics = bool(re.search(r"^\s*\[[^\]]+\]\s*$", body, re.MULTILINE)) or len(body.splitlines()) >= 2
    script = detect_script(body) if looks_like_lyrics else ""
    if script == "tamil":
        return {"tamil": body, "tanglish": ""}
    if script == "tanglish":
        return {"tamil": "", "tanglish": body}
    raise LyricsBackendError(
        "could not parse lyrics response: use JSON {\"tamil\", \"tanglish\"}, two blocks split by "
        "'=== TANGLISH ===', or a single block of Tamil or Tanglish lyrics"
    )


# --------------------------------------------------------------------------- backends
def _gemini(prompt: str) -> str:
    key = config.env("GEMINI_API_KEY")
    model = config.env("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"},
    }
    r = httpx.post(url, json=body, headers={"x-goog-api-key": key}, timeout=TIMEOUT)
    if r.status_code != 200:
        raise LyricsBackendError(f"gemini HTTP {r.status_code}: {r.text[:300]}")
    parts = r.json()["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts)


def _groq(prompt: str) -> str:
    key = config.env("GROQ_API_KEY")
    model = config.env("GROQ_MODEL", "llama-3.3-70b-versatile")
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.9,
        "response_format": {"type": "json_object"},
    }
    r = httpx.post("https://api.groq.com/openai/v1/chat/completions", json=body,
                   headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT)
    if r.status_code != 200:
        raise LyricsBackendError(f"groq HTTP {r.status_code}: {r.text[:300]}")
    return r.json()["choices"][0]["message"]["content"]


def _ollama_host() -> str:
    return config.env("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")


def _ollama_up() -> bool:
    try:
        return httpx.get(_ollama_host() + "/api/tags", timeout=2).status_code == 200
    except Exception:
        return False


def _ollama(prompt: str) -> str:
    body = {
        "model": config.env("OLLAMA_MODEL", "llama3.1"),
        "messages": [{"role": "user", "content": prompt}],
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.9},
    }
    r = httpx.post(_ollama_host() + "/api/chat", json=body, timeout=httpx.Timeout(600.0, connect=5.0))
    if r.status_code != 200:
        raise LyricsBackendError(f"ollama HTTP {r.status_code}: {r.text[:300]}")
    return r.json()["message"]["content"]


BACKENDS: dict[str, tuple[Callable[[], bool], Callable[[str], str]]] = {
    "gemini": (lambda: bool(config.env("GEMINI_API_KEY")), _gemini),
    "groq": (lambda: bool(config.env("GROQ_API_KEY")), _groq),
    "ollama": (_ollama_up, _ollama),
}


def available_backends() -> list[str]:
    return [n for n, (ok, _) in BACKENDS.items() if ok()] + ["manual"]


_MANUAL_WHY = ""


def manual_reason(chosen: str | None = None, errors: list[str] | None = None) -> str:
    """Why lyrics are being pasted by hand (shown to the user). Without arguments: the reason
    recorded by the last generate_lyrics call."""
    if chosen is None and errors is None and _MANUAL_WHY:
        return _MANUAL_WHY
    if errors:
        return "Manual lyrics mode (the LLM backends failed: " + "; ".join(errors)[:200] + ")"
    if config.env("LYRICS_BACKEND", "auto").lower() == "manual":
        return "Manual lyrics mode (LYRICS_BACKEND=manual)"
    if chosen == "manual" and any(config.env(k) for k in ("GEMINI_API_KEY", "GROQ_API_KEY")):
        return "Manual lyrics mode (--lyrics-backend manual)"
    if any(config.env(k) for k in ("GEMINI_API_KEY", "GROQ_API_KEY")):
        return "Manual lyrics mode"
    return "Manual lyrics mode (no LLM key found)"


def choose_backend(name: str = "auto") -> str:
    name = (name or config.env("LYRICS_BACKEND", "auto")).lower()
    if name == "auto":
        name = config.env("LYRICS_BACKEND", "auto").lower()
    if name == "auto":
        return available_backends()[0]
    if name != "manual" and name not in BACKENDS:
        raise LyricsBackendError(f"unknown lyrics backend '{name}'")
    return name


def generate_lyrics(
    brief: Brief,
    out_dir: Path,
    backend: str = "auto",
    wait_for_paste: Callable[[Path, Path], None] | None = None,
) -> Lyrics:
    """Generate lyrics. Writes prompt.txt (always) and response.txt into out_dir.

    For the manual backend, `wait_for_paste(prompt_path, response_path)` is called and must
    return once the user has pasted the chatbot reply into response.txt.
    """
    if brief.instrumental:
        raise LyricsBackendError("instrumental preset: lyrics are skipped")
    out_dir.mkdir(parents=True, exist_ok=True)
    prompt = build_prompt(brief)
    prompt_path = out_dir / "prompt.txt"
    response_path = out_dir / "response.txt"
    prompt_path.write_text(prompt, encoding="utf-8")

    chosen = choose_backend(backend)
    order = [chosen] + [b for b in available_backends() if b != chosen]
    errors = []
    for name in order:
        if name == "manual":
            if wait_for_paste is None:
                raise LyricsBackendError(
                    f"no LLM backend available ({'; '.join(errors) or 'no keys set'}). "
                    f"Paste {prompt_path} into any free chatbot and save its reply to {response_path}."
                )
            if not response_path.exists() or not has_content(response_path.read_text(encoding="utf-8")):
                response_path.write_text(RESPONSE_TEMPLATE, encoding="utf-8")
            global _MANUAL_WHY
            _MANUAL_WHY = manual_reason(chosen, errors)
            wait_for_paste(prompt_path, response_path)
            raw = response_path.read_text(encoding="utf-8")
            if not has_content(raw):  # user edited lyrics.ta.txt / lyrics.tanglish.txt directly
                files = {k: (out_dir / f).read_text(encoding="utf-8") if (out_dir / f).exists() else ""
                         for k, f in (("tamil", "lyrics.ta.txt"), ("tanglish", "lyrics.tanglish.txt"))}
                if any(v.strip() for v in files.values()):
                    raw = json.dumps(files, ensure_ascii=False)
        else:
            try:
                raw = BACKENDS[name][1](prompt)
            except (LyricsBackendError, httpx.HTTPError, KeyError, IndexError) as e:
                errors.append(f"{name}: {e}")
                continue
            response_path.write_text(raw, encoding="utf-8")
        return lyrics_from_raw(raw, name)
    raise LyricsBackendError("all lyrics backends failed: " + "; ".join(errors))


def lyrics_from_raw(raw: str, backend: str = "manual") -> Lyrics:
    """Parse a reply (any supported format) into Lyrics; a missing script stays empty."""
    data = parse_response(raw)
    ta, tl = data["tamil"], data["tanglish"]
    return Lyrics(
        tamil=_clean(ta) if ta.strip() else "",
        tanglish=_clean(tl) if tl.strip() else "",
        name_tamil=str(data.get("name_tamil", "") or "").strip(),
        title=str(data.get("title", "") or "").strip(),
        backend=backend,
        raw=raw,
    )


def _clean(text: str) -> str:
    text = text.replace("\\n", "\n").replace("\r\n", "\n")
    # normalise tags like "[Verse 1]" / "[CHORUS]" to "[verse]" / "[chorus]"
    def fix(m: re.Match) -> str:
        tag = re.sub(r"\s*\d+$", "", m.group(1).strip().lower())
        return f"[{tag}]"
    text = re.sub(r"^\s*\[([^\]]+)\]\s*$", fix, text, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def save_lyrics(lyr: Lyrics, ta_path: Path, tanglish_path: Path, meta_path: Path) -> None:
    """Writes only the scripts that exist (a stale file for a missing script is removed)."""
    for path, text in ((ta_path, lyr.tamil), (tanglish_path, lyr.tanglish)):
        if text.strip():
            path.write_text(text, encoding="utf-8")
        else:
            path.unlink(missing_ok=True)
    meta_path.write_text(json.dumps(
        {"title": lyr.title, "name_tamil": lyr.name_tamil, "backend": lyr.backend}, ensure_ascii=False, indent=2
    ), encoding="utf-8")


def model_lyrics(brief: Brief, tamil: str, tanglish: str, take_index: int = 0) -> tuple[str, str]:
    """Which lyric text the music model sings for a take -> (text, script).

    tamil -> Tamil script; tanglish -> romanised; both -> alternate per take so scoring
    can pick whichever the model pronounces better.
    """
    if brief.instrumental:
        return "[inst]", "none"
    if not tanglish.strip():  # only one script provided: sing what exists
        return tamil, "tamil"
    if not tamil.strip():
        return tanglish, "tanglish"
    if brief.language == "tamil":
        return tamil, "tamil"
    if brief.language == "tanglish":
        return tanglish, "tanglish"
    return (tamil, "tamil") if take_index % 2 == 0 else (tanglish, "tanglish")
