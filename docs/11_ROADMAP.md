# Roadmap

## Built (v0.2)

Version **0.2.0**, branch `main`, December 2026. (The work was done on the branch `rebuild-v0.1`, which is merged into `main`.) Everything in this section exists in the code and has tests (`python -m pytest`).

### Built in v0.1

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


### Fixed in v0.2: the 12 known issues of v0.1

The 12 known issues listed in v0.1 are fixed, each with a test:

| # | was | now |
|---|---|---|
| 1 | Old whisper transcripts reused after regenerating. | Transcripts are cached by the **sha1 of the wav** (`transcripts\<hash>_<whisper size>.json`); `lyric_timing.json` stores the take's hash too. A new take never reuses old text or timing. |
| 2 | Tanglish-only lyrics scored 0 %; no subtitles. | Tanglish is compared with the transcript **romanised** (both as phonetic keys); videos align Tanglish lines the same way. |
| 3 | "Next:" hints had unquoted paths. | Hints use the short run id (`python -m paattu score 123731`); any path printed is quoted. |
| 4 | Regenerating deleted old takes silently. | Old takes, transcripts, scores and `final\` move to `RUN\archive\<time>\` (the path is printed). `--replace` deletes instead. |
| 5 | HF Space: one failed take stopped the batch. | Finished takes are kept, failures are recorded in `takes\meta.json`, and `resume` makes **only the missing takes** (same seeds), on every backend. |
| 6 | `new-brief` crashed on bad answers. | It asks again until the answer is valid. |
| 7 | `requirements-gpu.txt` comments were wrong. | Only `demucs` goes in `.venv`; torch and ACE-Step stay in `acestep-venv`. |
| 8 | Settings missing from `.env.example`. | `WHISPER_DEVICE`, `PAATTU_DTYPE`, `ARTIST_NAME`, `PAATTU_DOWNLOADS` added with comments. |
| 9 | Colab notebook fetched only `rebuild-v0.1`. | It tries `main`, then `rebuild-v0.1`, then its embedded copy (one constant: `GITHUB_BRANCHES`). |
| 10 | Dead code in `Preset.structure_for`. | Removed. |
| 11 | PASS/FAIL read from `report.md` text. | The verdict is stored in `run.json["verdict"]` (and per take in `scores.json`); `runs`, `report` and `pick` read it. |
| 12 | Manual-mode message said "no LLM key found" wrongly. | It says "Manual lyrics mode (LYRICS_BACKEND=manual)" when keys exist. |

### New in v0.2

- **Tamil quality:** `language: tamil` is the default; short songs get a 1 verse + 1 chorus + short outro prompt with 6–9 syllable lines, and QA warns about extra sections and lines over 10 syllables. `--bpm` and `--clarity` on `generate`/`make`/`resume`/`batch`.
- **Fairer scoring:** strict and **lenient** recall (sound-alike Tamil letters folded, see [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md)). The bar uses strict; ranking uses lenient; the report says when lenient would pass.
- **Your ears count:** `listen` plays the top takes and stores your 1–5 ratings; rated takes rank first.
- **Previews start at the first chorus** (whisper word times), with the old 25 % rule as fallback. (This was roadmap item 3.)
- **Docs:** one complete guide, `docs\paattu-studio-guide.pdf` (and `.html`), built from these files by `python scripts\build_docs_pdf.py`.
- **Speed:** `server start|stop|status` keeps ACE-Step loaded between jobs; `batch` does lyrics for many briefs first, then generates them unattended; an ETA from your own past timings is printed before each local generation. (`batch` covers most of roadmap item 4; CSV input is still open.)

## Known issues (still open in v0.2)

| issue | what it means for you | what to do today |
|---|---|---|
| **Tamil pronunciation.** Whisper recall is the check that fails most (your run 123731: 59 % and 36 % strict, 63 % and 38 % lenient; the bar needs 70 %). | Many takes FAIL the bar even when they sound fine to a Tamil speaker. | Listen and rate (`listen`), use `--clarity`, short lines, `language: tamil`, more takes. Roadmap item 2. |
| **RAM on a 16 GB PC.** The generator and the worker use about 10 GB of RAM. | With a browser or chat apps open, takes get 3 to 5 times slower. | Close apps, `server stop` when done. See [08_TROUBLESHOOTING.md](08_TROUBLESHOOTING.md). |
| **First job after an idle break is slow** (283 s instead of 63 s). | Windows paged the worker to disk. | Close other apps while the worker waits. |
| **Full-length songs (3 min) on 4 GB VRAM.** Out-of-memory fallbacks can shorten takes (×0.75). | A `full` song may come out shorter than 180 s. | Use Colab (16 GB GPU) for `full` songs. |
| **Whisper runs on the CPU.** `.venv` has no CUDA torch. | Scoring takes about 1 to 2 minutes per minute of audio. | Normal. Leave it running. |
| **Lenient recall is a heuristic.** It folds sound-alike letters by a fixed table. | It can count a word as heard that a listener would call wrong. | The bar still uses strict recall. Your ears decide (`listen`). |
| **No UI.** Everything is typed in PowerShell. | More typing, more chances for typos. | The daily flow in [00_START_HERE.md](00_START_HERE.md). Roadmap item 1. |

## Not verified

These things are built and tested with automatic tests, but were **not** checked for real on your PC, or cannot be checked by paattu. Treat them as "should work", not "proven".

- **A full v0.2 vocal song on your PC.** All 4 runs in `runs\` were **generated** on 16 Dec 2026, before v0.2 (v0.2 started on 17 Dec). Runs 123731 and 113023 were **scored again** with v0.2 (their `run.json` has strict and lenient recall), so v0.2 scoring and reports are checked on real takes. But no song was generated, rated with `listen` and picked with v0.2 yet. The v0.2 timings (63 s per take through the worker) come from 60 s **instrumental** test takes. (`"version": 1` in `job.json` is the file format, not the paattu version.)
- **That `--clarity` really raises recall.** It is not measured yet. Compare `recall` in `report.md` with and without it on the same brief.
- **That lenient recall matches what a listener hears.** Not measured against human ratings yet. Your `listen` ratings will show it over time.
- **The chorus-start preview on a real vocal take.** Tested with made-up word times, not checked by ear.
- **`batch` end to end** (several real briefs, worker started by `batch`, unattended generation). Tested with fake generators only.
- **Colab and the HF Space with v0.2.** The notebook and the Space backend were not re-run after the v0.2 changes. The Space API can change at any time (`python -m paattu space-info`).
- **The lyrics LLM backends (Gemini, Groq, Ollama) in v0.2.** Your `.env` uses `LYRICS_BACKEND=manual`. The API backends are tested with fake replies only.
- **ACE-Step's training-data claim** ("licensed, royalty-free and synthetic") and the licences of the downloaded weights. See [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md).

## Next

These are planned but **not built** yet.

| order | item | what it is | why in this order |
|---|---|---|---|
| 1 | **Gradio UI (v0.3)** | A web page on your PC: brief form, lyrics editor with live QA, a player for each take with its scores, one-click pick and download. | Today's main pain is speed of *your* work: typing commands, opening files, listening to takes one by one. A UI helps every song, needs no new AI, and is low risk. |
| 2 | **Better Tamil pronunciation (v0.4)**: LoRA fine-tune of ACE-Step 1.5 on Tamil, plus a Tamil G2P pass | Train a small LoRA add-on on licensed or self-recorded Tamil singing (kuthu, gaana, folk, devotional). G2P would rewrite lyrics into a spelling the model pronounces better. | Recall is the check that fails most (your real run: 59 % and 36 %). It is the biggest quality gain, but it needs training data with clear rights and a bigger GPU (Colab or rented), so it comes after the UI. |
| 3 | **Batch briefs from CSV** | One spreadsheet row per order → brief files → `batch`. (`batch` itself exists since v0.2.) | Useful once orders grow. |
| 4 | **Multi-voice duets** | Male + female parts in one song. | Depends on what ACE-Step can do reliably. Needs prompt and lyrics-format work. |
| idea | **Suno import** | Import audio from a **paid** Suno plan as takes, then score/master/video with paattu. | Only an idea. Suno free-tier audio can't be sold (see [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md)), so it would need a clear check of plan terms. Today the generic `--import` already accepts a zip of audio files, after a `job.json` is written with `--backend colab`. |
