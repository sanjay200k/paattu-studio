# How it works, stage by stage

This page follows one song from the brief to the finished files. Each stage says what it does, why it exists, which files it reads and writes, which Python module does the work, and what can go wrong.

"RUN" below means the run folder, for example `runs\20261218-115951_birthday-divya\`. The real numbers on this page come from that run: your first song made from start to finish with v0.2, on 18 Dec 2026. Where an English song behaves differently, the numbers come from run `20261219-220007_melody-dilshani` (19 Dec 2026). For a shorter, simpler view, read [the big picture](big_picture.md).

## The whole pipeline

```mermaid
flowchart LR
    subgraph make [Make the song]
        direction TB
        A[brief.yaml<br/>you write it] --> B[1. Lyrics<br/>lyrics.py]
        B --> C[2. Lyrics QA<br/>lyrics_qa.py]
        C -->|errors: fix<br/>or override| B
        C -->|you approve| D[3. Music<br/>generate.py]
        D --> E[4. Scoring<br/>score.py, audio.py]
    end
    subgraph finish [Finish the song]
        direction TB
        F[5. Pick a take<br/>you or auto] --> G[6. Mastering<br/>post.py]
        G --> H[7. Preview<br/>preview.py]
        G --> I[8. Lyric videos<br/>video.py]
        H --> J[9. Report<br/>report.py]
        I --> J
        J --> K[final/ folder<br/>songs, preview, videos]
        K --> L[10. Deliver<br/>deliver.py]
    end
    make --> finish
```

You can run the stages one by one (`lyrics`, `generate`, `score`, `pick`) or all together (`make`). See [03_COMMANDS.md](03_COMMANDS.md).

---

## Stage 0: the brief

- **What it does:** describes the song. Who it is for, the occasion, the relationship, three memories, the mood, and the **preset** (a ready-made music style).
- **Why:** the lyrics and the music style both come from it.
- **Input:** a YAML file such as `briefs\birthday-divya.yaml`. `new-brief` writes it from your answers, or you write it yourself in PyCharm. YAML is a simple text format of `key: value` lines. Don't paste YAML into the terminal: it is a file, not a command.
- **Output:** a new run folder. The checked brief is saved as `RUN\brief.yaml`, and your original file is copied to `RUN\brief.source.yaml`.
- **Module:** `paattu/brief.py` checks the brief (the `Brief` class). `paattu/runs.py` makes the folder (`create_run`).
- **What can go wrong:**
  - `invalid brief ... memories must contain exactly 3 items`: a vocal song needs exactly 3 memories.
  - `unknown preset 'xyz'`: the preset name must be one of the files in `presets\`.
  - `recipient_name is required for vocal songs`.

All fields are explained in [05_BRIEFS_PRESETS_LYRICS.md](05_BRIEFS_PRESETS_LYRICS.md).

## Stage 1: lyrics

- **What it does:** builds a detailed instruction text (a **prompt**) from the brief and sends it to a **large language model** (LLM, a text AI such as Gemini). The LLM replies with the lyrics in Tamil script and in Tanglish. With no LLM key, or with `LYRICS_BACKEND=manual`, *you* are the messenger: you paste the prompt into any chatbot and paste the reply back.
- **Why:** good, personal, original lyrics are the heart of a custom song.
- **Input:** `RUN\brief.yaml`. For some presets a style sample from `templates\lyrics\*.txt` is added to the prompt (birthday, love, family, creator_intro).
- **Output:**
  - `prompt.txt`: the text sent to the LLM (always written).
  - `response.txt`: the raw reply.
  - `lyrics.ta.txt`: Tamil-script lyrics.
  - `lyrics.tanglish.txt`: Tanglish lyrics.
  - `lyrics.json`: the song title and the name in Tamil script, if the LLM gave them, plus which backend wrote the lyrics.
- **Module:** `paattu/lyrics.py`. `build_prompt` makes the prompt. `generate_lyrics` calls the backend. `parse_response` reads the reply. `save_lyrics` writes the files.
- **Backends (who writes the lyrics):** `gemini`, `groq`, `ollama` (an LLM on your own PC) and `manual`. With `auto`, the first one that is available wins. If one fails, the next is tried, and `manual` is the last resort.
- **What can go wrong:**
  - `could not parse lyrics response`: the reply is not in a format paattu understands. See the formats in [05_BRIEFS_PRESETS_LYRICS.md](05_BRIEFS_PRESETS_LYRICS.md).
  - `Not accepted: response.txt contains the prompt ...` or `... text copied from the PowerShell terminal`: the wrong thing was pasted. paattu refuses it and waits. Keep only the chatbot's reply.
  - The wrong run's `response.txt` was opened. That is why paattu prints the run id in big digits and opens **this run's** files itself.
  - `gemini HTTP 429` or `groq HTTP 429`: the free quota is used up for now. paattu tries the next backend.
  - Instrumental presets (`jingle`, `reel_background`) skip this stage completely.

## Stage 2: lyrics QA (quality check)

- **What it does:** checks the lyrics automatically **before** spending GPU time on them.
- **Why:** generation is slow (minutes per take). A missing name in the chorus or a copied film line should be caught first.
- **Hard errors** (they block generation unless you override):
  - a section tag that is not allowed, such as `[verse 1]` or `[hook]`;
  - lines before the first section tag;
  - no `[chorus]` at all;
  - the name appears fewer than 2 times in a `[chorus]`;
  - a banned phrase (from `data\banned_phrases.txt`, for example famous film hooks);
  - more than 15 % English words in the Tamil-script lyrics;
  - a script that is needed for the brief's `language` is empty, or the Tamil file has no Tamil letters.
- **Warnings** (shown, but they don't block): the sections differ from the preset, uneven syllable counts in a section, the Tamil and Tanglish versions don't line up, some English words present.
- **Input:** `lyrics.ta.txt`, `lyrics.tanglish.txt`, `brief.yaml`, `lyrics.json`.
- **Output:** `qa.json` (errors, warnings, syllable counts).
- **Module:** `paattu/lyrics_qa.py` (`run_qa`, `qa_run`) with helpers from `paattu/tamil.py`.
- **The approval prompt:** after QA you see `Approve lyrics? [y]es / [r]e-check after editing / [q]uit`. You can edit the lyrics files in Notepad, then press `r` to check again. If QA has errors, `y` means "yes, anyway". That choice is saved in `run.json` as `"qa_override": true`, and `report.md` says "QA overridden by user".
- **What can go wrong:** a false "name missing" error when the Tamil spelling differs from what QA expects. Add `tamil_name` to the brief. See [08_TROUBLESHOOTING.md](08_TROUBLESHOOTING.md).

## Stage 3: music generation

- **What it does:** turns the lyrics and the style into audio with **ACE-Step 1.5**, an open AI music model. It makes N **takes**: versions of the same song, each with a different **seed** (the random starting number). With the default `language: tamil`, every take sings the Tamil script. With `language: both`, the takes take turns: take 1 sings the Tamil script, take 2 the Tanglish, take 3 Tamil, and so on. The scorer then shows which script the model pronounces better.
- **Why several takes:** AI music is random. One take may mumble, another may be clear. Making 2 to 4 and picking the best is cheaper than fixing a bad one.
- **Input:** the lyrics files and `brief.yaml`.
- **Output:**
  - `job.json`: every setting for every take (lyrics sent, seed, model, BPM, duration). It is written **before** generation, so the run can be repeated exactly.
  - `takes\take_01.wav`, `takes\take_02.wav`, ...: the raw takes, 48 kHz, 16-bit, stereo.
  - `takes\meta.json`: per take: time taken, VRAM peak, any memory fallbacks.
  - `local_generate.log`: the full log from ACE-Step (local backend only).
  - Before new takes are made, the previous ones (with their transcripts, scores, report and `final\`) are moved to `archive\<time>\`. If some takes fail, the others are kept, and `resume` makes only the missing ones.
- **What is sent to the model:**
  - A **caption**: the preset's style tags + the mood + "clear female tamil vocals, tamil lyrics". In your real run 115951 (with `--clarity`): `tamil pop, birthday celebration, upbeat, acoustic guitar, tabla, claps, bright, joyful, catchy chorus, happy, clear female tamil vocals, tamil lyrics, clear diction, slow vocal delivery, vocals upfront`, at 99 bpm instead of the preset's 110.
  - The lyrics, with tags rewritten for ACE-Step (`[verse]` becomes `[Verse]`, `[inst]` becomes `[Instrumental]`). If the preset starts with an intro and the lyrics don't, an empty `[Intro]` is added.
  - BPM (beats per minute; `--bpm` overrides it, `--clarity` lowers it by 10 % and adds "clear diction, slow vocal delivery, vocals upfront" to the caption), duration (15, 60 or 180 seconds), 8 inference steps, and the seed.
- **Module:** `paattu/generate.py` (`build_job`, `get_backend`, `run_generation` and the backend classes). For the local and Colab backends, the actual ACE-Step work is done by `notebooks/colab_generate.py`.
- **Backends:** `local` (your GPU, the default), `hf_space` (a free online demo), `colab` (Google's free cloud GPU). Compared in [04_SETUP_AND_CONFIG.md](04_SETUP_AND_CONFIG.md). With `local`, if the worker from `python -m paattu server start` is running, the job is sent to it and the ~6 minute model load is skipped. An ETA from your past timings is printed first.
- **What can go wrong:**
  - **CUDA out of memory** on the 4 GB card. The generator then tries, in order: fewer steps (8 → 4), a shorter take (×0.75), more offloading to the CPU, a smaller model. A take that still fails is skipped and the others carry on.
  - Silent takes (NaN): fixed by using bfloat16 on older GPUs. See [08_TROUBLESHOOTING.md](08_TROUBLESHOOTING.md).
  - HF Space quota used up, or Colab disconnects.
- **English songs:** the caption always says "tamil vocals, tamil lyrics", and the job always says `"vocal_language": "ta"`. Run 220007 was sent this way, with English lyrics. So the singer may have a Tamil accent.

## Stage 4: scoring

- **What it does:** gives each take a score from 0 to 100 and sorts the takes best first.
  1. **whisper** (a speech-recognition model) writes down what it hears in Tamil. paattu then counts what share of the lyric words it found. This share is called **recall**. It is measured strictly (used for PASS/FAIL) and leniently, forgiving sound-alike letters (used for ranking).
  2. It checks whether the **name** was heard.
  3. It measures **loudness** (LUFS), **clipping** (distortion from being too loud), **silent gaps** inside the song, and **duration**.
- **Why:** listening to 4 takes of 60 seconds again and again is slow. The score puts the most promising take first. You still make the final choice by ear.
- **Input:** `takes\take_XX.wav`, `lyrics.ta.txt`, `brief.yaml`, `job.json`.
- **Output:** `transcripts\<hash>_<size>.json` (what whisper heard, word by word, with times; named after the audio's hash so a new take is always transcribed again), `scores.csv`, `scores.json`, `report.md` (pre-master version), and the verdict in `run.json`.
- **Module:** `paattu/score.py` (whisper and the maths), `paattu/audio.py` (loudness, peak, silence through ffmpeg).
- **What can go wrong:** low recall even when the singing sounds fine. Whisper is not perfect on sung Tamil. Details and fixes are in [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md).
- **English songs:** whisper is told to listen for Tamil, so recall is about 0 % (run 220007: 0 % for both takes). See [English songs always say FAIL](06_QUALITY_SCORING.md#english-songs-always-say-fail).

## Stage 5: pick

- **What it does:** you choose one take. `make` and `resume` first offer to play the top takes and ask your 1–5 ratings (also available as `python -m paattu listen RUN`); rated takes then rank first. They show the top 3 and suggest the best. With `--yes`, the best is picked automatically. With the `pick` command you give the number yourself.
- **Why:** the score is a guide. Your ears decide, and your ratings are saved in `run.json`.
- **Output:** `run.json` gets `"picked": 2` (for example).

## Stage 6: post-processing (mastering)

- **What it does:** makes the picked take ready to deliver. "Mastering" is the last polishing step of a song.
  1. Cuts silence from the start and the end.
  2. Adds a very short fade-in (0.03 s) and a fade-out (up to 2 s).
  3. Sets the loudness to **-14 LUFS** with a true peak of at most **-1.5 dBTP**, in two passes with ffmpeg's `loudnorm` filter. -14 LUFS is the level YouTube and Spotify play songs at.
  4. Writes `final.wav` (48 kHz, 24-bit) and `final.mp3` (320 kbps) with tags (title, artist, a comment with the seed and run name).
  5. Optional (`--stems`): uses **demucs** to split the take into vocals and music. It writes `instrumental.wav` (and `.mp3`), and with `--vocal-gain` it can make the voice louder or quieter.
- **Input:** `takes\take_XX.wav`.
- **Output:** `final\final.wav`, `final\final.mp3`, and with `--stems` also `final\instrumental.*` and `final\stem_vocals.wav` / `stem_no_vocals.wav`.
- **Module:** `paattu/post.py` (`master`, `normalize`, `split_stems`, `rebalance`).
- **What can go wrong:** ffmpeg is missing from PATH (`ffmpeg failed` errors), or demucs is not installed (then stems are skipped with a yellow message).

## Stage 7: preview

- **What it does:** cuts a 20-second sample starting at the **first chorus** (found from whisper's word times; about a quarter of the way into the song if the chorus is not found). In run 115951 the preview starts at 31.4 s of `final.mp3`, and whisper heard the first chorus word (திவ்யா) at 31.6 s: the preview starts right on the chorus. In the English run 220007 no line was matched, so it started 25 % into the song. It adds a beep (or your own voice tag, if `templates\voice_tag.wav` exists) every 6 seconds and saves it as a low-quality 96 kbps MP3.
- **Why:** you can send it to the customer before payment without giving away the full song.
- **Output:** `final\preview.mp3`.
- **Module:** `paattu/preview.py` (`make_preview`).

## Stage 8: lyric videos

- **What it does:** makes two MP4 videos with the lyrics shown in time with the singing: 1080×1920 (tall) and 1920×1080 (wide). The Tamil line is shown large, with the Tanglish line under it. The background is a plain dark purple, or your picture with `--background`.
- **How the timing works:** whisper's word times from stage 4 are matched to the lyric lines with fuzzy matching (text that is "close enough"). Each line appears 0.15 s before it is sung. Lines that can't be matched are spread evenly in the gaps. Unmatched lines at the **start** are placed just before the first matched line, one typical line length each (since v0.2.1), so they don't appear during the instrumental intro.
- **Real check (run 115951):** whisper heard nothing in the first 26 s, so verse lines 1 to 3 were not matched. Before the v0.2.1 fix, line 1 appeared at 0.35 s, during the intro. Now it appears at 9.9 s, and line 3 at 20.9 s (whisper heard line 3 at about 22.6 s). From verse line 4 to the end, the lines match whisper's times. Only the last line appears about 1.4 s late. Watch the video once before you send it.
- **English songs (run 220007):** no line was matched at all, so all 10 lines are spread evenly, about 5.4 s each, from 1.85 s to the end. They are not in time with the singing.
- **Output:** `final\video_9x16.mp4`, `final\video_16x9.mp4`, the subtitle files `final\lyrics_9x16.ass` and `final\lyrics_16x9.ass`, and `lyric_timing.json` (when each line appears).
- **Module:** `paattu/video.py` (`render_videos`). The Noto Sans Tamil font is downloaded to `assets\fonts\` the first time.
- **What can go wrong:** text shows as boxes (font download failed). If the video fails, the song is still finished: you get a yellow `video skipped: ...` line. Use `--no-video` to skip videos on purpose.

## Stage 9: report

- **What it does:** writes `report.md`: the brief summary, the backend and seed, generation times, the ranked takes table (with strict and lenient recall and your rating), and (after pick) the quality bar of the final master with an **Overall: PASS** or **FAIL**. The decision itself is stored in `run.json["verdict"]`, which `runs`, `report` and `pick` read.
- **Module:** `paattu/report.py` (`write_report`, `quality_bar`, `verdict`).
- It is written twice: once after scoring ("pre-master" status) and again after pick (final verdict). The `bpm` line shows the tempo the takes were really made at, for example `bpm: 99 (clarity, from 110)`.

## Stage 10: deliver

- **What it does:** `python -m paattu deliver RUN` copies exactly the files to send into `RUN\deliver\` and writes two messages in Tanglish, ready to paste into WhatsApp:
  - `preview_message.txt`: goes with `preview.mp3`, **before** payment.
  - `whatsapp_message.txt`: goes with `final.mp3`, both videos and the lyrics, **after** payment. It lists the files and has the licence line "for personal use and your own channel / social media".
- **Why:** sending the wrong file (the full song before payment, or a file from another run) is the easiest mistake to make. One folder per order, made by the program, avoids it.
- **Input:** `final\` (after `pick`), the lyrics files, `brief.yaml`.
- **Output:** `deliver\final.mp3`, `video_9x16.mp4`, `video_16x9.mp4`, `lyrics.ta.txt` (and `lyrics.tanglish.txt` if it exists), `preview.mp3`, `whatsapp_message.txt`, `preview_message.txt`. Running it again rebuilds the folder (for example after picking another take).
- **Module:** `paattu/deliver.py` (`build_delivery`).
- **What can go wrong:** `no ...final.mp3: pick a take first`. Run `pick` first. A missing video is listed as `missing:`; run `pick` again with videos on.

---

## The run folder lifecycle and resume

Every run folder has a `run.json` file that records which stages are done, with a time stamp. The stages, in order, are:

`lyrics` → `approved` → `generate` → `score` → `pick`

### Part 1: lyrics and approval

```mermaid
flowchart TD
    S([make BRIEF:<br/>new run folder]) --> L(lyrics done?)
    L -- no --> LY[write lyrics:<br/>response.txt, LLM<br/>or manual paste]
    LY --> AP
    L -- yes --> AP(QA and approval)
    AP -- "q, Ctrl+C, crash, or<br/>QA errors with --yes" --> STOP([stops and prints<br/>python -m paattu resume RUN])
    AP -- y --> OK[mark 'approved'<br/>go to part 2]
    STOP -.-> R([resume RUN<br/>skips done stages]) -.-> L
```

`resume` looks at what is done and runs only the rest. It also **infers** stages from files, so older runs without `run.json` work too:

| stage counts as done if... |
|---|
| `lyrics`: a lyrics file has text (or the preset is instrumental) |
| `approved`: marked in `run.json` (always true for instrumentals) |
| `generate`: there are at least as many `takes\take_*.wav` files as takes in `job.json` |
| `score`: `scores.json` exists |
| `pick`: `final\final.wav` exists |

When an earlier stage is redone, every later stage is forgotten. For example, new lyrics clear `approved`, `generate`, `score` and `pick` from `run.json`.

### Part 2: music, scoring and the final files

```mermaid
flowchart TD
    OK[approved] --> G(which backend?)
    G -- colab --> EXP[write job.json, stop.<br/>You run the notebook<br/>in Colab]
    EXP --> IMP[resume RUN<br/>--import takes.zip]
    G -- "local or hf_space" --> GEN[generate takes]
    GEN -- error --> STOP([stops: resume makes<br/>only the missing takes])
    IMP --> SC[mark 'generate',<br/>score, mark 'score']
    GEN --> SC
    SC --> PK[pick, master,<br/>preview, video]
    PK --> DONE([final/ ready<br/>report.md: PASS or FAIL])
```

Each stage is saved in `run.json` as soon as it is done (`lyrics`, `approved`, `generate`, `score`, `pick`). That is why `resume` can always carry on.

Your real run `20261218-115951_birthday-divya` went through every stage. Its `run.json` after `pick`:

```json
{
  "stages": {
    "lyrics": "2026-12-18T12:03:53",
    "approved": "2026-12-18T12:04:25",
    "generate": "2026-12-18T12:11:52",
    "score": "2026-12-18T12:17:35",
    "pick": "2026-12-18T12:42:49"
  },
  "qa_override": false,
  "verdict": {
    "stage": "final",
    "pass": false,
    "take": "take_01",
    "checks": [{"name": "lyric words recognised >= 70%", "value": "62%", "ok": false}, "...4 more, all ok..."],
    "recall_strict": 0.622,
    "recall_lenient": 0.622,
    "lenient_would_pass": false,
    "rating": null,
    "at": "2026-12-18T12:42:49"
  },
  "picked": 1
}
```

(The `verdict` part is shortened here.) The timeline shows the real speed with the worker warm: lyrics pasted at 12:03, approved at 12:04, both takes done at 12:11, scored at 12:17. There is no `ratings` part and `"rating": null`: no rating reached paattu. During `make` the music player took the keyboard, so the numbers went to the player and the terminal only got Enter (= skip). Since this fix, paattu says `saved: ...` or `skipped` after each take, and asks `Rate again?` if nothing was saved. Click back in the terminal before you type. Rate it so the ranking learns from you:

```powershell
python -m paattu listen 115951
```

Before v0.2 (run `20261216-123731_birthday-priya`, generated on 16 Dec) the same steps took 24 minutes of generation, and the best take had 59 % strict recall.
