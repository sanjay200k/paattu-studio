# Roadmap

## Built (v0.2.1)

Version **0.2.1**, branch `main`, 18 December 2026. v0.2.1 is the "ready for paid orders" update after the first real song (see [New in v0.2.1](#new-in-v021)). (The work was done on the branch `rebuild-v0.1`, which is merged into `main`.) Everything in this section exists in the code and has tests (`python -m pytest`).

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
| 3 | "Next:" hints had unquoted paths. | Hints use the short run id (`python -m paattu score 115951`); any path printed is quoted. |
| 4 | Regenerating deleted old takes silently. | Old takes, transcripts, scores and `final\` move to `RUN\archive\<time>\` (the path is printed). `--replace` deletes instead. |
| 5 | HF Space: one failed take stopped the batch. | Finished takes are kept, failures are recorded in `takes\meta.json`, and `resume` makes **only the missing takes** (same seeds), on every backend. |
| 6 | `new-brief` crashed on bad answers. | It asks again until the answer is valid. |
| 7 | `requirements-gpu.txt` comments were wrong. | Only `demucs` goes in `.venv`; torch and ACE-Step stay in `acestep-venv`. |
| 8 | Settings missing from `.env.example`. | `WHISPER_DEVICE`, `PAATTU_DTYPE`, `ARTIST_NAME`, `PAATTU_DOWNLOADS` added with comments. |
| 9 | Colab notebook fetched only `rebuild-v0.1`. | It fetches from `main`, then uses its embedded copy (one constant: `GITHUB_BRANCHES`). Since v0.2.1 the old `rebuild-v0.1` branch is no longer tried. |
| 10 | Dead code in `Preset.structure_for`. | Removed. |
| 11 | PASS/FAIL read from `report.md` text. | The verdict is stored in `run.json["verdict"]` (and per take in `scores.json`); `runs`, `report` and `pick` read it. |
| 12 | Manual-mode message said "no LLM key found" wrongly. | It says "Manual lyrics mode (LYRICS_BACKEND=manual)" when keys exist. |

### New in v0.2

- **Tamil quality:** `language: tamil` is the default; short songs get a 1 verse + 1 chorus + short outro prompt with 6–9 syllable lines, and QA warns about extra sections and lines over 10 syllables. `--bpm` and `--clarity` on `generate`/`make`/`resume`/`batch`.
- **Fairer scoring:** strict and **lenient** recall (sound-alike Tamil letters folded, see [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md)). The bar uses strict; ranking uses lenient; the report says when lenient would pass.
- **Your ears count:** `listen` plays the top takes and stores your 1–5 ratings; rated takes rank first.
- **Previews start at the first chorus** (whisper word times), with the old 25 % rule as fallback.
- **Docs:** one complete guide, `docs\paattu-studio-guide.pdf` (and `.html`), built from these files by `python scripts\build_docs_pdf.py`.
- **Speed:** `server start|stop|status` keeps ACE-Step loaded between jobs; `batch` does lyrics for many briefs first, then generates them unattended; an ETA from your own past timings is printed before each local generation. (CSV input for `batch` is still open.)

### New in v0.2.1

Made after the first real order (run 115951) went through the whole pipeline. Each item has tests in `tests\test_v021.py`.

- **`deliver RUN`:** makes `RUN\deliver\` with `final.mp3`, both videos, the lyrics, `preview.mp3`, a ready WhatsApp message with the licence line (`whatsapp_message.txt`) and a separate `preview_message.txt` for before payment.
- **Play summary:** `pick` and `make` end with the paths of the 3 files to play (song, preview, video) and the `deliver` command.
- **Beginner safety:**
  - Every question with a default refuses a typed "Enter" ("Enter (happy)") and says to press the key.
  - `new-brief` shows Tamil spelling guesses when the Tamil name is blank (Divya → `திவ்யா`) and saves the one you accept as `tamil_name`. Names that start with D now guess த first.
  - While waiting for pasted lyrics, the run id is shown in big digits and **this run's** `prompt.txt` / `response.txt` open by themselves (`--open`, default on).
  - A `response.txt` that holds the prompt itself or terminal text (`You are a Tamil lyricist`, `RULES`, `PS F:\`) is refused, with what to paste instead.
- **Subtitle timing fix:** lyric lines that whisper didn't match at the start of the song no longer appear during the instrumental intro (found in run 115951: verse line 1 was on screen at 0.35 s, now 9.9 s).
- **Report fix:** the `bpm` line shows the tempo the takes were made at (`99 (clarity, from 110)`), not the preset's.
- **Rating step says what it saved:** after each take, `saved: take_01 clarity 4, overall 3` or `take_01 skipped (nothing typed)`. If nothing was saved: a warning that the music player may have taken the keyboard, and `Rate again?` (tests in `tests\test_ratings_make.py`).

### Proved by the first real song (run 115951)

Run `20261218-115951_birthday-divya`, 18 Dec 2026, on your GTX 1650. You made the brief, lyrics and takes; `pick`, the timing check and `deliver` were run on it while these docs were updated (same day).

| what | result |
|---|---|
| **v0.2 `make` end to end on the real GPU** | `new-brief` → `make --takes 2 --clarity` → manual paste → approve → generate → score: all stages done, no errors (`run.json` stages `lyrics` 12:03 to `score` 12:17). Your `make` stopped at the rating step (no rating was saved: the music player had the keyboard). Then `pick 115951 1`, run separately, made `final.wav/.mp3`, the preview and both videos in 41 s. |
| **Warm-worker generation** | Proven: `job ... (server)`, `model acestep-v15-turbo already loaded: no load time`. 2 takes in **7.2 min**: 292 s (first take, worker had been idle) + 137 s. Before v0.2 (run 123731) the same 2 takes took 24.0 min. |
| **`--clarity`** | Works as designed: 110 → 99 bpm, the caption ends with "clear diction, slow vocal delivery, vocals upfront", the report shows `bpm: 99 (clarity, from 110)`. Whether it **raises recall** is still not proven (see below). |
| **Tamil-only lyrics** | Works: only Tamil pasted, QA passed with one warning (`tanglish: empty`), both takes sung in Tamil script, scored in Tamil mode, video shows Tamil only. |
| **Name heard** | Yes in both takes (whisper wrote `திவியா`). |
| **Preview starts at the chorus** | Yes, by whisper's word times: the preview starts at 31.4 s of `final.mp3`, and the first chorus word was heard at 31.6 s. Not checked by ear during this update; play it once. |
| **Lyric videos** | Both rendered, Tamil letters correct (Noto Sans Tamil), checked on frames: at 12 s verse line 1 is on screen, at 33 s chorus line 1. From verse line 4 on, lines appear 0.15 s before they are sung. **Found and fixed:** verse lines 1 to 3 were not matched by whisper and appeared from 0.35 s, during the intro, up to 15 s too early. v0.2.1 places them just before the first matched line (now 9.9 s, 15.4 s, 20.9 s; whisper heard line 3 at about 22.6 s). Still open: line 3 is about 1.7 s early, and the last line about 1.4 s late. |
| **FAIL but sounds good** | The bar says FAIL (62 % < 70 %); by ear it sounds good. The other four checks of the final master pass (-13.94 LUFS, -1.50 dBTP, name, no gaps). |
| **`deliver`** | Run on 115951: all 7 files and both messages made. |

## Known issues (still open in v0.2.1)

| issue | what it means for you | what to do today |
|---|---|---|
| **Tamil pronunciation and whisper.** Whisper recall is the check that fails most. First real v0.2 song (run 115951): 62 % and 49 % strict, 62 % and 51 % lenient; before v0.2 (run 123731): 59 % and 36 %. The bar needs 70 %. | Takes FAIL the bar even when they sound good to a Tamil speaker (115951 does). Part of it is whisper, not the singer: in 115951 whisper skipped the first 26 s of take_01. | Your ears decide: [FAIL but sounds good](06_QUALITY_SCORING.md#fail-but-sounds-good). Rate with `listen`, use `--clarity`, 8–9 syllable lines, more takes. Roadmap item 2. |
| **Subtitle times of unmatched lines are estimates.** When whisper misses lines, their times are guessed from the neighbouring lines. | In 115951, verse lines 1 to 3 are placed by estimate (line 3 about 1.7 s early); the last line shows about 1.4 s late. | Watch the video once before sending. |
| **RAM on a 16 GB PC.** The generator and the worker use about 10 GB of RAM. | With a browser or chat apps open, takes get 3 to 5 times slower. | Close apps, `server stop` when done. See [08_TROUBLESHOOTING.md](08_TROUBLESHOOTING.md). |
| **First job after an idle break is slow** (283 s instead of 63 s). | Windows paged the worker to disk. | Close other apps while the worker waits. |
| **Full-length songs (3 min) on 4 GB VRAM.** Out-of-memory fallbacks can shorten takes (×0.75). | A `full` song may come out shorter than 180 s. | Use Colab (16 GB GPU) for `full` songs. |
| **Whisper runs on the CPU.** `.venv` has no CUDA torch. | Scoring takes about 1 to 2 minutes per minute of audio. | Normal. Leave it running. |
| **Lenient recall is a heuristic.** It folds sound-alike letters by a fixed table. | It can count a word as heard that a listener would call wrong. | The bar still uses strict recall. Your ears decide (`listen`). |
| **English songs.** There is no `language: english`. See [English songs](#english-songs) below. | An English song always says FAIL (run 220007: 0 %), may have a Tamil accent, has no chorus preview, and its video lines are not in time. | Use [recipe C](recipes.md#c-make-an-english-song), and judge by ear. |
| **No UI.** Everything is typed in PowerShell. | More typing, more chances for typos. | The daily flow in [00_START_HERE.md](00_START_HERE.md). Roadmap item 1. |

### English songs

paattu was built for Tamil. Run 220007 (19 Dec 2026, English lyrics, run as `tanglish`) showed four limits:

| limit | reason | seen in run 220007 |
|---|---|---|
| The model is asked for a Tamil singer. | The caption always says "tamil vocals, tamil lyrics", and the job says `vocal_language: ta`. | Both are in its `job.json`. |
| The score doesn't work. | Whisper's language is always `ta`. | 0 % recall, name "no", both takes FAIL. |
| The subtitles are not in time. | They need whisper's words. No line was matched. | 10 lines, spread evenly. |
| The preview misses the chorus. | The chorus is found from the same words. | "starts 25% in; chorus not found" |

**Planned fix, not built yet:** a `language: english` option in the brief. It would ask for English vocals, tell the model and whisper that the language is English, compare English words with English words, and ask the chatbot for English lyrics. Subtitle times and the chorus preview should then work too, because they use the same whisper words.

## Not verified

These things are built and tested with automatic tests, but were **not** checked for real on your PC, or cannot be checked by paattu. Treat them as "should work", not "proven".

- **`listen` on a real run.** Not yet. No run has ratings in its `run.json`: not 115951, 220007 or 123731. In 115951 the music player took the keyboard, so the numbers went to the player and only Enter (= skip) reached paattu. paattu now says what it saved after each take and asks `Rate again?` when nothing was saved. The rating step inside `make`/`resume` is tested with real typed input (`tests\test_ratings_make.py`), but not yet in your PyCharm terminal with a real player.
- **That `--clarity` really raises recall.** 115951 (with `--clarity`, new short-song lyrics) got 62 %, and 123731 (without, older crowded lyrics) 59 %. The lyrics differ, so this proves nothing. Compare the same brief with and without `--clarity`.
- **That lenient recall matches what a listener hears.** Not measured against human ratings yet. Your `listen` ratings will show it over time.
- **The new opening-line subtitle timing on other songs.** Checked on 115951 only. Run 220007 can't show it, because none of its lines were matched.
- **How well ACE-Step sings English.** Run 220007 was made and picked, but no rating or listening note is saved, and whisper can't measure it. The Tamil accent is a risk we expect from the settings, not something measured.
- **`deliver` for an English song.** Tested on a copy of run 220007: it works, and prints a harmless `missing: lyrics.ta.txt`. Nothing is recorded about sending it.
- **The v0.2.1 beginner-safety features in a real order** (typed-Enter refusal, Tamil-name guesses, big run id, auto-open, pasted-prompt refusal). Tested with automatic tests and a scripted `new-brief` session, not yet used for a real customer.
- **`batch` end to end** (several real briefs, worker started by `batch`, unattended generation). Tested with fake generators only.
- **Colab and the HF Space with v0.2.** The notebook and the Space backend were not re-run after the v0.2 changes. The Space API can change at any time (`python -m paattu space-info`).
- **The lyrics LLM backends (Gemini, Groq, Ollama) in v0.2.** Your `.env` uses `LYRICS_BACKEND=manual`. The API backends are tested with fake replies only.
- **ACE-Step's training-data claim** ("licensed, royalty-free and synthetic") and the licences of the downloaded weights. See [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md).

## Next

These are planned but **not built** yet.

| order | item | what it is | why in this order |
|---|---|---|---|
| 1 | **Gradio UI (v0.3)** | A web page on your PC: brief form, lyrics editor with live QA, a player for each take with its scores, one-click pick and download. | Today's main pain is speed of *your* work: typing commands, opening files, listening to takes one by one. A UI helps every song, needs no new AI, and is low risk. |
| 2 | **Better Tamil pronunciation (v0.4)**: LoRA fine-tune of ACE-Step 1.5 on Tamil, plus a Tamil G2P pass | Train a small LoRA add-on on licensed or self-recorded Tamil singing (kuthu, gaana, folk, devotional). G2P would rewrite lyrics into a spelling the model pronounces better. | Recall is the check that fails most (run 115951: 62 % and 49 %; before v0.2: 59 % and 36 %). It is the biggest quality gain, but it needs training data with clear rights and a bigger GPU (Colab or rented), so it comes after the UI. |
| 3 | **English songs (`language: english`)** | See [English songs](#english-songs) above. | A small change that makes the score, subtitles and preview useful for English orders. |
| 4 | **Batch briefs from CSV** | One spreadsheet row per order → brief files → `batch`. (`batch` itself exists since v0.2.) | Useful once orders grow. |
| 5 | **Multi-voice duets** | Male + female parts in one song. | Depends on what ACE-Step can do reliably. Needs prompt and lyrics-format work. |
| idea | **Suno import** | Import audio from a **paid** Suno plan as takes, then score/master/video with paattu. | Only an idea. Suno free-tier audio can't be sold (see [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md)), so it would need a clear check of plan terms. Today the generic `--import` already accepts a zip of audio files, after a `job.json` is written with `--backend colab`. |
