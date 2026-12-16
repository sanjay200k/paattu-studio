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
    memories = "\n".join(f"  {i}. {m}" for i, m in enumerate(brief.memories, 1))
    return f"""You are a Tamil lyricist writing an ORIGINAL song for a paying customer.

BRIEF
- Recipient name: {brief.recipient_name} (pronounced: {brief.pronunciation})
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
6. Lines within a section should have an equal (or nearly equal, +-1) number of syllables so they sing evenly. Keep lines short: 6-10 syllables.
7. Chorus must be catchy and repeatable. No stage directions, no emojis, no translations in brackets.
8. Return BOTH versions with identical sections and line-by-line correspondence:
   - "tamil": Tamil script
   - "tanglish": the same lyrics in Tanglish (romanised Tamil, as people type on WhatsApp)
{sample_block}
OUTPUT: only a JSON object, no markdown fences, with keys:
{{"title": "...", "name_tamil": "<recipient name in Tamil script>", "tamil": "<full lyrics with \\n line breaks>", "tanglish": "<full lyrics with \\n line breaks>"}}
"""


# --------------------------------------------------------------------------- parsing
def parse_response(text: str) -> dict:
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.IGNORECASE | re.MULTILINE).strip()
    m = re.search(r"\{.*\}", t, flags=re.DOTALL)
    if m:
        try:
            data = json.loads(m.group(0))
            if "tamil" in data and "tanglish" in data:
                return data
        except json.JSONDecodeError:
            pass
    # fallback: "TAMIL:" ... "TANGLISH:" blocks
    m2 = re.search(r"tamil\s*:?\s*\n(.*?)\n\s*tanglish\s*:?\s*\n(.*)", t, flags=re.IGNORECASE | re.DOTALL)
    if m2:
        return {"tamil": m2.group(1).strip(), "tanglish": m2.group(2).strip()}
    raise LyricsBackendError("could not parse lyrics response: expected JSON with 'tamil' and 'tanglish'")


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
            if not response_path.exists():
                response_path.write_text("", encoding="utf-8")
            wait_for_paste(prompt_path, response_path)
            raw = response_path.read_text(encoding="utf-8")
        else:
            try:
                raw = BACKENDS[name][1](prompt)
            except (LyricsBackendError, httpx.HTTPError, KeyError, IndexError) as e:
                errors.append(f"{name}: {e}")
                continue
            response_path.write_text(raw, encoding="utf-8")
        data = parse_response(raw)
        return Lyrics(
            tamil=_clean(data["tamil"]),
            tanglish=_clean(data["tanglish"]),
            name_tamil=str(data.get("name_tamil", "")).strip(),
            title=str(data.get("title", "")).strip(),
            backend=name,
            raw=raw,
        )
    raise LyricsBackendError("all lyrics backends failed: " + "; ".join(errors))


def _clean(text: str) -> str:
    text = text.replace("\\n", "\n").replace("\r\n", "\n")
    # normalise tags like "[Verse 1]" / "[CHORUS]" to "[verse]" / "[chorus]"
    def fix(m: re.Match) -> str:
        tag = re.sub(r"\s*\d+$", "", m.group(1).strip().lower())
        return f"[{tag}]"
    text = re.sub(r"^\s*\[([^\]]+)\]\s*$", fix, text, flags=re.MULTILINE)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def save_lyrics(lyr: Lyrics, ta_path: Path, tanglish_path: Path, meta_path: Path) -> None:
    ta_path.write_text(lyr.tamil, encoding="utf-8")
    tanglish_path.write_text(lyr.tanglish, encoding="utf-8")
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
    if brief.language == "tamil":
        return tamil, "tamil"
    if brief.language == "tanglish":
        return tanglish, "tanglish"
    return (tamil, "tamil") if take_index % 2 == 0 else (tanglish, "tanglish")
