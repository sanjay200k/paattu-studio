"""Lyric videos: 1080x1920 (reels) and 1920x1080, timed Tamil subtitles via ASS + ffmpeg."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import httpx
from rapidfuzz import fuzz

from . import config, tamil
from .audio import duration, run_ffmpeg

FONT_FAMILY = "Noto Sans Tamil"
FONT_URLS = {
    "NotoSansTamil-Regular.ttf": [
        "https://github.com/notofonts/notofonts.github.io/raw/main/fonts/NotoSansTamil/hinted/ttf/NotoSansTamil-Regular.ttf",
        "https://github.com/google/fonts/raw/main/ofl/notosanstamil/NotoSansTamil%5Bwdth,wght%5D.ttf",
    ],
    "NotoSansTamil-Bold.ttf": [
        "https://github.com/notofonts/notofonts.github.io/raw/main/fonts/NotoSansTamil/hinted/ttf/NotoSansTamil-Bold.ttf",
    ],
}
FORMATS = {"9x16": (1080, 1920), "16x9": (1920, 1080)}
BG_COLOR = "0x1b1035"


# --------------------------------------------------------------------------- font
def ensure_font(fonts_dir: Path = config.FONTS_DIR) -> Path:
    fonts_dir.mkdir(parents=True, exist_ok=True)
    for name, urls in FONT_URLS.items():
        dst = fonts_dir / name
        if dst.exists() and dst.stat().st_size > 10_000:
            continue
        for url in urls:
            try:
                r = httpx.get(url, follow_redirects=True, timeout=60)
                if r.status_code == 200 and len(r.content) > 10_000:
                    dst.write_bytes(r.content)
                    break
            except httpx.HTTPError:
                continue
    reg = fonts_dir / "NotoSansTamil-Regular.ttf"
    if not reg.exists():
        raise RuntimeError(f"could not download Noto Sans Tamil; put the TTF in {fonts_dir}")
    return reg


# --------------------------------------------------------------------------- timing
@dataclass
class TimedLine:
    text: str
    sub: str
    start: float
    end: float
    matched: bool = False


def align_lines(lines: list[str], words: list[dict], total: float, min_score: float = 50.0,
                search: int = 60, latin: bool = False) -> list[tuple[float, float, bool]]:
    """Monotonic fuzzy alignment of lyric lines to whisper words -> [(start, end, matched)].

    latin=True: the lines are Tanglish; both sides are compared as Latin phonetic keys
    (whisper's Tamil words are romanised first)."""
    spans: list[tuple[float, float, bool] | None] = []
    if latin:
        norm_words = [" ".join(tamil.latin_keys(w["word"])) for w in words]
    else:
        norm_words = [tamil.normalize(w["word"]) for w in words]
    p = 0
    for line in lines:
        toks = tamil.latin_keys(line) if latin else tamil.tokens(line)
        k = max(1, len(toks))
        target = " ".join(toks)
        best, best_j = 0.0, -1
        for j in range(p, min(len(words), p + search)):
            cand = " ".join(norm_words[j:j + k])
            s = fuzz.ratio(target, cand)
            if s > best:
                best, best_j = s, j
        if best_j >= 0 and best >= min_score:
            last = min(len(words) - 1, best_j + k - 1)
            spans.append((words[best_j]["start"], words[last]["end"], True))
            p = last + 1
        else:
            spans.append(None)
    return _fill_gaps(spans, total)


def _typical_line(spans: list) -> float:
    """Median start-to-start time of two neighbouring lines that were both matched (fallback 4 s)."""
    gaps = sorted(b[0] - a[0] for a, b in zip(spans, spans[1:]) if a is not None and b is not None and b[0] > a[0])
    if not gaps:
        return 4.0
    return min(8.0, max(2.0, gaps[len(gaps) // 2]))


def _fill_gaps(spans: list, total: float) -> list[tuple[float, float, bool]]:
    n = len(spans)
    if n == 0:
        return []
    if all(s is None for s in spans):
        lead, step = min(2.0, total * 0.05), (total - min(2.0, total * 0.05)) / n
        return [(lead + i * step, lead + (i + 1) * step, False) for i in range(n)]
    out = list(spans)
    i = 0
    while i < n:
        if out[i] is not None:
            i += 1
            continue
        j = i
        while j < n and out[j] is None:
            j += 1
        right = out[j][0] if j < n else total - 0.5
        if i > 0:
            left = out[i - 1][1]
        else:
            # unmatched opening lines are sung just before the first matched line, not during the
            # instrumental intro: give each a typical line length, counted back from `right`
            typical = _typical_line(out)
            left = max(0.5, right - typical * (j - i))
        step = max(0.5, (right - left) / (j - i))
        for k in range(i, j):
            out[k] = (left + (k - i) * step, left + (k - i + 1) * step, False)
        i = j
    # sanity: monotonic, minimum 1 s on screen, never past the end
    fixed = []
    for idx, (s, e, m) in enumerate(out):
        nxt = out[idx + 1][0] if idx + 1 < n else total
        s = max(0.0, min(s, total))
        e = min(max(e, s + 1.0), nxt if nxt > s else e, total)
        fixed.append((round(s, 2), round(max(e, s + 0.3), 2), m))
    return fixed


def build_timed_lines(main_text: str, sub_text: str, words: list[dict], total: float,
                      offset: float = 0.0, latin: bool | None = None) -> list[TimedLine]:
    main = tamil.lyric_lines(main_text)
    sub = tamil.lyric_lines(sub_text) if sub_text else []
    if len(sub) != len(main):
        sub = [""] * len(main)
    shifted = [{**w, "start": w["start"] - offset, "end": w["end"] - offset} for w in words]
    if latin is None:  # Tanglish main lines: align in Latin
        latin = not tamil.has_tamil(main_text)
    spans = align_lines(main, shifted, total, latin=latin)
    lead = 0.15  # show a line slightly before it is sung
    out = []
    for i, (line, s2, (st, en, m)) in enumerate(zip(main, sub, spans)):
        nxt = spans[i + 1][0] - lead if i + 1 < len(spans) else total
        # keep each line on screen until the next appears (max +3 s hang), never overlapping it
        en = min(max(en, min(nxt, en + 3.0)), nxt)
        out.append(TimedLine(line, s2, round(max(0.0, st - lead), 2), round(max(en, st), 2), m))
    return out


# --------------------------------------------------------------------------- ASS
def ass_time(t: float) -> str:
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def build_ass(lines: list[TimedLine], size: tuple[int, int], title: str = "", total: float = 0.0) -> str:
    w, h = size
    vertical = h > w
    main_fs = 74 if vertical else 66
    sub_fs = 44 if vertical else 40
    margin_v = int(h * (0.42 if vertical else 0.10))
    align = 2
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{FONT_FAMILY},{main_fs},&H00FFFFFF,&H0000D7FF,&H00301010,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,{align},80,80,{margin_v},1
Style: Sub,{FONT_FAMILY},{sub_fs},&H00B4E6FF,&H00FFFFFF,&H00301010,&H80000000,0,0,0,0,100,100,0,0,1,3,1,{align},80,80,{max(20, margin_v - main_fs - 30)},1
Style: Title,{FONT_FAMILY},{main_fs + 10},&H0000D7FF,&H00FFFFFF,&H00301010,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,8,80,80,{int(h * 0.08)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    if title:
        first = lines[0].start if lines else min(4.0, total)
        ev.append(f"Dialogue: 1,{ass_time(0)},{ass_time(max(3.0, min(first, 6.0)) if lines else total)},Title,,0,0,0,,{{\\fad(400,400)}}{ass_escape(title)}")
    for ln in lines:
        ev.append(f"Dialogue: 0,{ass_time(ln.start)},{ass_time(ln.end)},Main,,0,0,0,,{{\\fad(200,200)}}{ass_escape(ln.text)}")
        if ln.sub:
            ev.append(f"Dialogue: 0,{ass_time(ln.start)},{ass_time(ln.end)},Sub,,0,0,0,,{{\\fad(200,200)}}{ass_escape(ln.sub)}")
    return header + "\n".join(ev) + "\n"


# --------------------------------------------------------------------------- render
def _filter_path(p: Path, cwd: Path) -> str:
    rel = os.path.relpath(p, cwd).replace("\\", "/")
    return rel.replace(":", "\\:").replace("'", "\\'")


def render_video(audio: Path, ass_file: Path, out: Path, size: tuple[int, int], background: Path | None = None,
                 fonts_dir: Path = config.FONTS_DIR, color: str = BG_COLOR) -> Path:
    w, h = size
    cwd = ass_file.parent
    subs = f"subtitles='{_filter_path(ass_file, cwd)}':fontsdir='{_filter_path(fonts_dir, cwd)}'"
    if background and background.exists():
        bg_in = ["-loop", "1", "-framerate", "30", "-i", str(background.resolve())]
        vf = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,{subs},format=yuv420p[v]"
    else:
        bg_in = ["-f", "lavfi", "-i", f"color=c={color}:s={w}x{h}:r=30"]
        vf = f"[0:v]{subs},format=yuv420p[v]"
    args = [*bg_in, "-i", str(audio.resolve()), "-filter_complex", vf, "-map", "[v]", "-map", "1:a",
            "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "22", "-r", "30",
            "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out.resolve())]
    import subprocess  # noqa: PLC0415

    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error", *args],
                       cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg video render failed: {p.stderr[-1500:]}")
    return out


def render_videos(run, take_n: int, audio: Path, background: Path | None = None,
                  formats: tuple[str, ...] = ("9x16", "16x9")) -> list[Path]:
    ensure_font()
    brief = run.brief()
    total = duration(audio)
    meta = run.read_json(run.lyrics_meta)
    title = meta.get("title") or brief.title or ""
    lines: list[TimedLine] = []
    if not brief.instrumental and run.has_lyrics():
        lines = timed_lines_for(run, take_n, total, brief)
        if lines and not any(l.matched for l in lines):
            print("note: no lyric line matched the transcript; lines are spread evenly")
    out = []
    for fmt in formats:
        size = FORMATS[fmt]
        ass = run.final_dir / f"lyrics_{fmt}.ass"
        ass.write_text(build_ass(lines, size, title, total), encoding="utf-8")
        out.append(render_video(audio, ass, run.final_dir / f"video_{fmt}.mp4", size, background))
    return out


def lyric_texts(run, brief) -> tuple[str, str]:
    """(main, sub) lyric text for subtitles. Works with only Tamil, only Tanglish, or both."""
    ta = run.lyrics_ta.read_text(encoding="utf-8") if run.lyrics_ta.exists() else ""
    tl = run.lyrics_tanglish.read_text(encoding="utf-8") if run.lyrics_tanglish.exists() else ""
    if not ta.strip():
        return tl, ""
    if brief.language == "tanglish" and tl.strip():
        return tl, ""
    if brief.language == "tamil" or not tl.strip():
        return ta, ""
    return ta, tl


def timed_lines_for(run, take_n: int, total: float, brief=None) -> list[TimedLine]:
    """Lyric lines timed against the take's whisper words. Cached in lyric_timing.json, keyed by
    the take's audio hash (a regenerated take never reuses old timing)."""
    from .audio import analyze  # noqa: PLC0415
    from .score import audio_sha1, get_transcript  # noqa: PLC0415

    brief = brief or run.brief()
    take = run.take(take_n)
    sha = audio_sha1(take)
    cache = run.path / "lyric_timing.json"
    main, sub = lyric_texts(run, brief)
    data = run.read_json(cache) if cache.exists() else {}
    if isinstance(data, dict) and data.get("take_sha1") == sha and data.get("main") == main and \
            abs(float(data.get("total", -1)) - total) < 0.05:
        return [TimedLine(l["text"], l.get("sub", ""), l["start"], l["end"], l["matched"]) for l in data["lines"]]
    words = get_transcript(run, take)["words"]
    # final.wav had its leading silence trimmed: shift whisper times by that amount
    offset = max(0.0, analyze(take).lead_silence - 0.05)
    lines = build_timed_lines(main, sub, words, total, offset)
    run.write_json(cache, {"take": take.name, "take_sha1": sha, "total": total, "main": main, "lines": [
        {"text": l.text, "sub": l.sub, "start": l.start, "end": l.end, "matched": l.matched} for l in lines]})
    return lines


def first_chorus_start(main_text: str, lines: list[TimedLine]) -> float | None:
    """Start time of the first [chorus] line that whisper actually matched (pure helper).
    None if the lyrics have no chorus or none of its lines matched."""
    idx = 0
    for tag, sec_lines in tamil.parse_sections(main_text):
        sec_lines = [l for l in sec_lines if not (l.startswith("(") and l.endswith(")"))]  # as lyric_lines
        if tag == "chorus":
            for k in range(idx, min(idx + len(sec_lines), len(lines))):
                if lines[k].matched:
                    return lines[k].start
            return None
        idx += len(sec_lines)
    return None


def chorus_start(run, take_n: int, audio: Path, brief=None) -> float | None:
    """When the first chorus starts in `audio` (the mastered final.wav), from whisper word times.
    None -> the preview falls back to 25 % into the song."""
    brief = brief or run.brief()
    if brief.instrumental or not run.has_lyrics():
        return None
    try:
        lines = timed_lines_for(run, take_n, duration(audio), brief)
    except Exception:
        return None
    return first_chorus_start(lyric_texts(run, brief)[0], lines)
