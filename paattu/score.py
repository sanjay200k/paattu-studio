"""Auto-rank takes: whisper intelligibility + audio health metrics -> weighted score."""
from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from rapidfuzz import fuzz, process

from . import config, tamil
from .audio import AudioMetrics, analyze

# Raw-take loudness is fixed in post, so it only nudges the ranking; gaps and clipping are not fixable.
WEIGHTS = {"recall": 0.35, "name": 0.15, "loudness": 0.05, "clipping": 0.15, "silence": 0.20, "duration": 0.10}
SPEECH_KEYS = ("recall", "name")


# --------------------------------------------------------------------------- pure maths
def word_recall(lyrics: str, transcript: str, threshold: int = 75) -> float:
    """Share of sung lyric words that fuzzy-match some transcript word (0..1)."""
    words = tokens_for_match(lyrics)
    heard = tokens_for_match(transcript)
    if not words:
        return 0.0
    if not heard:
        return 0.0
    hits = 0
    for w in words:
        m = process.extractOne(w, heard, scorer=fuzz.ratio, score_cutoff=threshold)
        hits += m is not None
    return hits / len(words)


def tokens_for_match(text: str) -> list[str]:
    return [t for t in tamil.tokens("\n".join(tamil.lyric_lines(text))) if len(t) > 1 or tamil.has_tamil(t)]


def name_heard(transcript: str, names: list[str], threshold: int = 80) -> bool:
    heard = tamil.tokens(transcript)
    for n in names:
        n = tamil.normalize(n)
        if not n:
            continue
        for part in n.split():
            if process.extractOne(part, heard, scorer=fuzz.ratio, score_cutoff=threshold):
                return True
        if fuzz.partial_ratio(n, tamil.normalize(transcript)) >= max(threshold, 90):
            return True
    return False


def loudness_score(lufs: float, target: float = config.QB_TARGET_LUFS, span: float = 6.0) -> float:
    if not math.isfinite(lufs):
        return 0.0
    return max(0.0, 1.0 - abs(lufs - target) / span)


def clipping_score(true_peak: float, clip_ratio: float) -> float:
    if clip_ratio >= 1e-3:
        return 0.0
    if true_peak > 0.0 or clip_ratio > 0:
        return 0.5
    return 1.0


def silence_score(max_inner: float, limit: float = config.QB_MAX_INNER_SILENCE) -> float:
    if max_inner <= limit:
        return 1.0
    return max(0.0, 1.0 - (max_inner - limit) / 4.0)


def duration_score(dur: float, target: float) -> float:
    if target <= 0:
        return 1.0
    return max(0.0, 1.0 - abs(dur / target - 1.0) / 0.5)


def weighted_total(sub: dict[str, float], instrumental: bool = False) -> float:
    keys = [k for k in WEIGHTS if not (instrumental and k in SPEECH_KEYS)]
    wsum = sum(WEIGHTS[k] for k in keys)
    return round(100.0 * sum(WEIGHTS[k] * sub.get(k, 0.0) for k in keys) / wsum, 1)


# --------------------------------------------------------------------------- whisper
_MODEL = None


def whisper_model():
    global _MODEL
    if _MODEL is None:
        from faster_whisper import WhisperModel  # noqa: PLC0415

        size, device, compute = config.whisper_settings()
        _MODEL = WhisperModel(size, device=device, compute_type=compute)
    return _MODEL


def transcribe(path: Path, language: str = "ta", initial_prompt: str | None = None) -> dict:
    segments, info = whisper_model().transcribe(
        str(path), language=language, word_timestamps=True, vad_filter=False,
        initial_prompt=initial_prompt, beam_size=5,
        condition_on_previous_text=False,  # avoids repetition loops on sung audio
        temperature=[0.0, 0.4],            # fewer slow fallbacks on CPU
    )
    words, texts = [], []
    for seg in segments:
        texts.append(seg.text.strip())
        for w in seg.words or []:
            words.append({"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3),
                          "p": round(w.probability, 3)})
    return {"language": info.language, "text": " ".join(texts), "words": words}


def transcript_path(run, take: Path) -> Path:
    d = run.path / "transcripts"
    d.mkdir(exist_ok=True)
    return d / f"{take.stem}.json"


def get_transcript(run, take: Path, prompt: str | None = None, force: bool = False) -> dict:
    p = transcript_path(run, take)
    if p.exists() and not force:
        return json.loads(p.read_text(encoding="utf-8"))
    t = transcribe(take, initial_prompt=prompt)
    p.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    return t


# --------------------------------------------------------------------------- scoring
@dataclass
class TakeScore:
    take: str
    total: float
    sub: dict[str, float]
    metrics: dict
    recall: float | None = None
    name_heard: bool | None = None
    script: str = ""
    seed: int | None = None
    transcript: str = field(default="", repr=False)

    def row(self) -> dict:
        m = self.metrics
        return {
            "take": self.take, "total": self.total, "seed": self.seed, "script": self.script,
            "recall": None if self.recall is None else round(self.recall, 3),
            "name_heard": self.name_heard, "lufs": m.get("lufs"), "true_peak": m.get("true_peak"),
            "clip_ratio": m.get("clip_ratio"), "max_inner_silence": m.get("max_inner_silence"),
            "duration": m.get("duration"),
            **{f"s_{k}": round(v, 3) for k, v in self.sub.items()},
        }


def score_audio(path: Path, target_seconds: float, instrumental: bool, lyrics: str = "",
                transcript: str = "", names: list[str] | None = None,
                metrics: AudioMetrics | None = None) -> TakeScore:
    m = metrics or analyze(path)
    sub = {
        "loudness": loudness_score(m.lufs),
        "clipping": clipping_score(m.true_peak, m.clip_ratio),
        "silence": silence_score(m.max_inner_silence),
        "duration": duration_score(m.duration, target_seconds),
    }
    rec = heard = None
    if not instrumental:
        rec = word_recall(lyrics, transcript)
        heard = name_heard(transcript, names or [])
        sub["recall"] = rec
        sub["name"] = 1.0 if heard else 0.0
    return TakeScore(take=path.stem, total=weighted_total(sub, instrumental), sub=sub, metrics=m.to_dict(),
                     recall=rec, name_heard=heard, transcript=transcript)


def score_run(run, progress=None) -> list[TakeScore]:
    brief = run.brief()
    takes = run.takes()
    if not takes:
        raise FileNotFoundError(f"no takes in {run.takes_dir}")
    job = run.read_json(run.job_file)
    by_index = {t["index"]: t for t in job.get("takes", [])}
    lyrics_ta = run.lyrics_ta.read_text(encoding="utf-8") if run.lyrics_ta.exists() else ""
    names = [n for n in (brief.recipient_name, brief.tamil_name, run.lyrics_name_tamil()) if n]
    results = []
    for take in takes:
        if progress:
            progress(take)
        transcript = ""
        if not brief.instrumental:
            # no lyric initial_prompt on purpose: it would bias whisper and inflate recall
            transcript = get_transcript(run, take)["text"]
        s = score_audio(take, brief.target_seconds, brief.instrumental, lyrics_ta, transcript, names)
        idx = int(take.stem.split("_")[-1])
        if idx in by_index:
            s.seed, s.script = by_index[idx].get("seed"), by_index[idx].get("script", "")
        results.append(s)
    results.sort(key=lambda s: s.total, reverse=True)
    write_scores(run, results)
    return results


def write_scores(run, results: list[TakeScore]) -> None:
    rows = [r.row() for r in results]
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with run.scores_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    run.write_json(run.scores_json, [r.row() | {"transcript": r.transcript} for r in results])
