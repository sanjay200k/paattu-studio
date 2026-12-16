# Roadmap

## Built: v0.1 (branch `rebuild-v0.1`, December 2026)

Everything below exists in the code today and is covered by the 167 tests.

| area | what works |
|---|---|
| Briefs | YAML briefs checked by pydantic, `tamil_name`, interactive `new-brief`. |
| Presets | 10 presets (8 vocal, 2 instrumental), structures per length (15 s / 60 s / 3 min). |
| Lyrics | Gemini, Groq and Ollama backends, plus manual paste. Three reply formats. Tamil + Tanglish. Style samples for 4 presets. |
| Lyrics QA | Section tags, name in the chorus (with Tamil transliteration guesses), banned phrases, English ratio, syllable balance, Tamil/Tanglish match. Approval loop with yes-anyway / re-check / quit. |
| Generation | ACE-Step 1.5 through three backends: `local` (separate venv, tuned for 4 GB VRAM with an OOM fallback ladder and a bf16 fix), `hf_space`, `colab` (notebook + validated `takes.zip` import). Reproducible `job.json`. |
| Scoring | faster-whisper recall, name check, LUFS, true peak, clipping, inner silence, duration. Weighted 0–100 ranking. |
| Post | Silence trim, fades, two-pass loudnorm to -14 LUFS / -1.5 dBTP, 24-bit WAV + 320k MP3 with tags. Optional demucs stems. |
| Preview | 20 s, 96k MP3, beep or voice-tag watermark. |
| Video | 9:16 and 16:9 lyric videos with whisper-timed Tamil + Tanglish subtitles. |
| Report | `report.md` with a PASS/FAIL quality bar. `runs` and `report` commands. |
| Resume | `run.json` stage tracking, stage inference from files, `resume` from any stage. |
| Tools | `doctor`, `local-test`, `space-info`. |

## Next

These are planned but **not built**. Nothing here exists in the code yet.

| order | item | what it is | why in this order |
|---|---|---|---|
| 1 | **Gradio UI (v0.2)** | A web page on your PC: brief form, lyrics editor with live QA, a player for each take with its scores, one-click pick and download. | Today's main pain is speed of *your* work: typing commands, opening files, listening to takes one by one. A UI helps every song, needs no new AI, and is low risk. |
| 2 | **Better Tamil pronunciation (v0.3)**: LoRA fine-tune of ACE-Step 1.5 on Tamil, plus a Tamil G2P pass | Train a small LoRA add-on on licensed or self-recorded Tamil singing (kuthu, gaana, folk, devotional). G2P would rewrite lyrics into a spelling the model pronounces better. | Recall is the check that fails most (your real run: 59 % and 33 %). It is the biggest quality gain, but it needs training data with clear rights and a bigger GPU (Colab or rented), so it comes after the UI. |
| 3 | **Chorus detection for previews** | Start the 20 s preview at the chorus instead of at 25 % of the song. (`make_preview` already has a `chorus_at` parameter that nothing fills in yet.) | Small and cheap. Better previews sell more. |
| 4 | **Batch briefs from CSV** | One spreadsheet row per order → many runs overnight. | Useful once orders grow. Most valuable on Colab or a bigger GPU. |
| 5 | **Multi-voice duets** | Male + female parts in one song. | Depends on what ACE-Step can do reliably. Needs prompt and lyrics-format work. |
| idea | **Suno import** | Import audio from a **paid** Suno plan as takes, then score/master/video with paattu. | Only an idea. Suno free-tier audio can't be sold (see [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md)), so it would need a clear check of plan terms. Today the generic `--import` already accepts a zip of audio files, after a `job.json` is written with `--backend colab`. |

## Known issues found while writing these docs

These are in the current code. None of them is fixed yet. They are listed so you are not surprised.

1. **Old whisper transcripts are reused after regenerating.** `score` caches transcripts by file name (`transcripts\take_01.json`). `generate` replaces the takes but doesn't delete the transcripts, so new takes get scored, and their videos timed, with the old text. Workaround: delete `RUN\transcripts\` after regenerating.
2. **Tanglish-only lyrics always score 0 % recall.** Recall is measured only against `lyrics.ta.txt`. If a run has only Tanglish lyrics, recall is 0 and the bar always FAILs. Lyric videos also need `lyrics.ta.txt`, so such a run gets no subtitles.
3. **"Next:" hints print paths without quotes.** After `lyrics`, `generate` and `score`, the suggested command contains `F:\AI automation\...` unquoted, so copy-pasting it fails. (The `resume` hints are quoted correctly.) Workaround: use the short run name.
4. **Regenerating deletes old takes without asking.** The local generator removes `takes\take_*.wav` before starting.
5. **HF Space: one failed take stops the batch.** With `hf_space`, if take 3 of 4 fails, the whole command stops. Takes 1 and 2 stay on disk but are not counted, and `resume` makes all takes again.
6. **`new-brief` crashes on a non-number BPM** (`ValueError`) instead of asking again. Invalid `language`/`vocal` answers give a pydantic error and you have to start over.
7. **`requirements-gpu.txt` has outdated comments** that say to install torch and ACE-Step into `.venv`. That contradicts the separate-venv design. Only the `demucs` line is current.
8. **Some settings are missing from `.env.example`:** `WHISPER_DEVICE`, `PAATTU_DTYPE`, `ARTIST_NAME`, `PAATTU_DOWNLOADS`.
9. **The Colab notebook downloads the script from the `rebuild-v0.1` branch** (`GITHUB_BRANCH` in `scripts\build_colab_notebook.py`). If that branch is merged and deleted, the notebook falls back to its embedded copy. That still works, but it may be older than `main`.
10. **Small dead code:** in `Preset.structure_for`, the line `if self.instrumental and not out:` can never run (instrumentals return earlier).
11. **The PASS check depends on report text.** `pick` and `runs` decide PASS/FAIL by searching `report.md` for `Overall: **PASS**`. Changing the report wording would break that silently.
12. **The manual-mode message says "no LLM key found"** even when keys exist but `LYRICS_BACKEND=manual` is set. Misleading, but harmless.
