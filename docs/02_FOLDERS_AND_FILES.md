# Folders and files

## The workspace on F:

The repo is only one part. ACE-Step and its large files sit **next to** the repo, not inside it:

```
F:\AI automation\paattu-studio\
├── Main_content\        this git repo (paattu). Its .venv holds only paattu's small packages.
├── ACE-Step-1.5\        the official ACE-Step 1.5 source code (git clone). Not part of this repo.
├── acestep-venv\        a separate Python 3.11 venv with torch + CUDA + ACE-Step (about 7 GB).
├── model_cache\         all big downloads and temp files, so nothing goes on C:
│   ├── checkpoints\     ACE-Step model weights (2B turbo, VAE, text encoder, LM: about 10.1 GB)
│   ├── hf\              Hugging Face cache
│   ├── tmp\             temp files of the ACE-Step process
│   ├── uv-cache\        uv's package cache
│   ├── pip-cache\       pip's package cache
│   ├── local_test\      output of `python -m paattu local-test`
│   ├── server\          the persistent worker (`python -m paattu server`): server.json, queue\, done\, logs\, server.log
│   └── timings.json     your past model-load and take times; the ETA before each local generation comes from here
└── tools\uv\            uv.exe, a fast installer used to build acestep-venv
```

## The repo (Main_content)

```
Main_content\
├── README.md                    short overview and a link to these docs
├── .env.example                 template of settings; copy it to .env
├── .env                         YOUR settings and secret keys. Never committed (in .gitignore).
├── .gitignore                   files git must ignore (.env, .venv, runs\*, fonts, big folders)
├── pytest.ini                   test settings: tests live in tests\, quiet output
├── requirements.txt             packages for paattu's .venv (CPU only; .venv is about 650 MB)
├── requirements-gpu.txt         optional: demucs for --stems (large download)
├── .venv\                       paattu's own Python environment. Not committed.
├── .idea\                       PyCharm project settings. Not committed.
├── .claude\, .mcp.json          Claude Code settings. Not part of paattu.
│
├── paattu\                      THE PROGRAM (Python package)
│   ├── __init__.py              package marker and version number (0.2.1)
│   ├── __main__.py              lets you run `python -m paattu`; sets the console to UTF-8
│   ├── cli.py                   the command-line app; doctor, presets, new-brief commands
│   ├── cli_pipeline.py          lyrics, generate, score, listen, pick, make, resume, report, runs, local-test, space-info
│   ├── cli_speed.py             server start/stop/status and batch
│   ├── server.py                client of the persistent ACE-Step worker (start, stop, submit a job, follow its log)
│   ├── timings.py               model_cache\timings.json and the ETA
│   ├── listen.py                plays a take in your music player and asks a 1-5 rating
│   ├── config.py                paths, .env loading, GPU detection, whisper settings, quality-bar numbers
│   ├── brief.py                 the Brief model: loads and checks a brief YAML
│   ├── presets.py               the Preset model: loads presets\*.yaml, picks a structure per length
│   ├── runs.py                  run folders: create, open by name, stage tracking in run.json
│   ├── lyrics.py                lyrics prompt, LLM backends, parsing of replies, saving
│   ├── lyrics_qa.py             lyrics checks (errors and warnings)
│   ├── tamil.py                 Tamil text helpers: normalise, syllables, sections, name transliteration, romanise, lenient folding
│   ├── generate.py              music backends (local, hf_space, colab), job.json, takes.zip import
│   ├── audio.py                 ffmpeg helpers: loudness, true peak, clipping, silence
│   ├── score.py                 whisper transcription and the take score
│   ├── post.py                  mastering: trim, fades, loudness, wav/mp3, demucs stems
│   ├── preview.py               20-second watermarked preview
│   ├── video.py                 lyric videos (subtitle timing, ASS files, ffmpeg render)
│   ├── report.py                quality bar and report.md
│   └── deliver.py               the deliver\ folder: files to send + WhatsApp messages
│
├── notebooks\
│   ├── colab_generate.py        THE ACE-Step generator script. Run by the local backend AND by Colab.
│   └── acestep_colab.ipynb      Google Colab notebook. Built from colab_generate.py; don't edit by hand.
│
├── scripts\
│   ├── build_colab_notebook.py  rebuilds acestep_colab.ipynb from colab_generate.py
│   ├── gen_command_docs.py      rewrites the option reference in docs\03_COMMANDS.md from --help
│   ├── build_docs_pdf.py        builds docs\paattu-studio-guide.pdf and .html from all the docs
│   └── vendor\mermaid.min.js    draws the diagrams for build_docs_pdf.py (MIT, offline copy)
│
├── presets\                     music styles, one YAML file each (see 05_BRIEFS_PRESETS_LYRICS.md)
│   ├── birthday.yaml  creator_intro.yaml  family.yaml  folk_fusion.yaml  jingle.yaml
│   └── kuthu.yaml  lofi.yaml  love.yaml  melody.yaml  reel_background.yaml
│
├── briefs\                      your briefs. new-brief saves here.
│   ├── example_birthday.yaml        Priya's 25th birthday (birthday preset, Tamil)
│   ├── example_love.yaml            Karthik, wedding anniversary (love preset, Tamil only, full length)
│   ├── example_creator_intro.yaml   "Chennai Kitchen" channel intro (Tamil, 15 s)
│   ├── example_instrumental.yaml    "Temple Morning Reel" background music (no vocals)
│   ├── birthday-divya.yaml          your real Tamil order (run 115951)
│   └── melody-dilshani.yaml         your real English song (run 220007; language: tanglish, 105 bpm)
│
├── templates\lyrics\            style samples added to the lyrics prompt (tone only, never copied)
│   └── birthday.txt  love.txt  family.txt  creator.txt
│
├── data\
│   ├── banned_phrases.txt       phrases lyrics may never contain (famous film hooks). One per line.
│   ├── english_allowlist.txt    Latin-letter words that don't count as "English" in lyrics QA
│   └── acestep_space_map.yaml   argument names of the HF Space API (for the hf_space backend)
│
├── assets\
│   ├── backgrounds\             put background pictures for videos here (empty in git)
│   └── fonts\                   Noto Sans Tamil is downloaded here on the first video. Not committed.
│
├── runs\                        one folder per song. Not committed (only .gitkeep).
├── tests\                       pytest tests (see 07_CODE_GUIDE.md)
└── docs\                        these documents (Markdown)
    ├── big_picture.md           how the whole program works, in plain words
    ├── recipes.md               copy-paste steps for every daily job
    ├── beginner_mistakes.md     what you see, why, and the fix
    ├── cheat_sheet.md           the one-page summary
    ├── 00_... to 11_...         the detailed docs
    ├── README.md                what is in docs\ and how to rebuild the PDF
    ├── paattu-studio-guide.pdf  the complete guide in one PDF. Built; don't edit by hand.
    └── paattu-studio-guide.html the same guide as one web page. Built; don't edit by hand.
```

---

## Inside a run folder

Example: `runs\20261218-115951_birthday-divya\`. The name is the **date and time** the run was made (2026-12-18, 11:59:51), then the preset and the name. The time part, `115951`, is the run's **short id**: commands accept it in place of the whole name, and paattu shows it in big digits when you paste lyrics, so you open the right folder. For a simple tree of a whole run, see [Where every file is](big_picture.md#where-every-file-is).

"Who writes it" names the command that creates or changes the file.

### Brief and lyrics

| file | what it is | who writes it, when |
|---|---|---|
| `brief.yaml` | The checked brief, with every field filled in (defaults included). | `lyrics` / `make`, when the run is created. |
| `brief.source.yaml` | An exact copy of the brief file you gave. | Same time. Only for reference. |
| `prompt.txt` | The full instruction text for the LLM. | `lyrics` / `make`, stage 1. Rewritten on each lyrics attempt. |
| `response.txt` | The LLM's raw reply. In manual mode you paste the chatbot reply here. It starts with `#` comment lines that show the allowed formats. | The LLM backend, or you. |
| `lyrics.ta.txt` | Lyrics in Tamil script with section tags. | Stage 1 (from `response.txt`). You may edit it. |
| `lyrics.tanglish.txt` | The same lyrics in Tanglish. | Stage 1. You may edit it. |
| `lyrics.json` | `title`, `name_tamil` (the name in Tamil as the LLM wrote it), `backend`. | Stage 1. |
| `qa.json` | The latest lyrics QA result: `errors`, `warnings`, syllable counts, `english_ratio`, `ok`. | Every QA check (approval, `generate`). |

### Generation

| file | what it is | who writes it, when |
|---|---|---|
| `job.json` | Every generation setting: model, caption, BPM, duration, steps, `base_seed`, and for each take its seed, script and the exact lyrics sent. Also a copy of the brief. After local generation it gets a `generation` block (GPU, VRAM peak, fallbacks). | `generate` / `make` / `resume --backend colab`, just before generating. |
| `takes\take_01.wav` ... | The raw takes. 48 kHz, 16-bit, stereo. | Stage 3 (local, hf_space), or `--import takes.zip` (Colab). |
| `takes\meta.json` | Per-take facts from the generator: model, steps, seconds taken, VRAM peak, fallbacks, failed takes, GPU, dtype, model-load seconds, and `server: true` if the worker made them. When only missing takes are made, the records of the other takes are kept. | The generator script (local, worker or Colab). |
| `takes\_raw\`, `takes\_job.json`, `takes\_import\` | Temporary files during generation or import. Removed when done. | Generator / import. |
| `local_generate.log` | The full output of the ACE-Step process. Read it when local generation fails. | Local backend. |

### Scoring and report

| file | what it is | who writes it, when |
|---|---|---|
| `transcripts\<hash>_<size>.json` | What whisper heard: full text plus every word with start/end time and confidence. The name is the start of the wav's sha1 plus the whisper size (`14bf1391db6d6d49_small.json`), so a regenerated take never reuses an old transcript. **Cached**: reused next time. (Old v0.1 files named `take_01.json` are ignored.) | `score`, the first time a take is scored. |
| `scores.csv` | One row per take, best first. Opens in Excel. Columns are explained in [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md). | `score`. |
| `scores.json` | Same as the CSV plus the whisper transcript of each take, and per take `bar_pass` and `checks` (the pre-master quality bar). | `score`. |
| `report.md` | The human-readable report with PASS/FAIL. | `score` (pre-master), then `pick` (final). |
| `run.json` | Which stages are done (with time stamps), `qa_override`, `picked`, **`verdict`** (the PASS/FAIL decision: stage, pass, take, every check, strict and lenient recall) and **`ratings`** (your `listen` ratings per take). | Every stage. |
| `lyric_timing.json` | When each lyric line starts and ends in the final song, and whether it was matched to whisper's words. Stores the take's audio hash; recomputed when the take changes. Also used to start the preview at the first chorus. | `pick`, while making the preview and videos. |
| `archive\<YYYYmmdd-HHMMSS>\` | Old takes, `takes\meta.json`, transcripts, scores, report, `lyric_timing.json` and `final\`, moved here before new takes are generated (`--replace` deletes them instead). | `generate` / `make` / `resume`, before new takes. |

### Final outputs (`final\`)

| file | what it is |
|---|---|
| `final.wav` | Mastered song, 48 kHz, 24-bit, -14 LUFS, with tags. |
| `final.mp3` | Same, 320 kbps MP3. |
| `preview.mp3` | 20 s from the first chorus (or 25 % in), 96 kbps, beep every 6 s. |
| `video_9x16.mp4` | 1080×1920 lyric video. |
| `video_16x9.mp4` | 1920×1080 lyric video. |
| `lyrics_9x16.ass`, `lyrics_16x9.ass` | The subtitle files used for the videos (ASS is a subtitle format with fonts and colours). |
| `lyrics.ta.txt`, `lyrics.tanglish.txt` | Copies of the lyrics for the customer. |
| `instrumental.wav`, `instrumental.mp3` | Only with `--stems`: the music without vocals, mastered. |
| `stem_vocals.wav`, `stem_no_vocals.wav` | Only with `--stems`: the raw separated parts. |

### Files to send (`deliver\`)

Made by `python -m paattu deliver RUN`, after `pick`. Rebuilt from scratch each time you run it.

| file | what it is | send it |
|---|---|---|
| `preview.mp3` | Copy of `final\preview.mp3`. | **Before** payment. |
| `preview_message.txt` | Tanglish message for the preview: what it is, and what comes after payment. | **Before** payment, with the preview. |
| `final.mp3`, `video_9x16.mp4`, `video_16x9.mp4` | Copies of the finished song and videos. | After payment. |
| `lyrics.ta.txt` (and `lyrics.tanglish.txt` if it exists) | The lyrics. | After payment. |
| `whatsapp_message.txt` | Tanglish message that lists the files and has the licence line "for personal use and your own channel / social media". | After payment, with the files. |

---

## What you may edit by hand

**Safe to edit:**

| file | notes |
|---|---|
| `.env` | Your settings. Restart the command after a change. |
| `briefs\*.yaml` | Your briefs. |
| `presets\*.yaml` | Change a style or add a new preset (see [07_CODE_GUIDE.md](07_CODE_GUIDE.md)). Keep the allowed section names. |
| `data\banned_phrases.txt` | Add film hooks you never want in lyrics. |
| `data\english_allowlist.txt` | Add Tanglish/loan words that should not count as English. |
| `templates\lyrics\*.txt` | Style samples for the prompt. |
| `RUN\response.txt` | Paste the chatbot reply here (manual mode). |
| `RUN\lyrics.ta.txt`, `RUN\lyrics.tanglish.txt` | Fix words before generation. Press `r` at the approval prompt (or run `generate` / `resume`) and QA runs again. |
| `assets\backgrounds\` | Add pictures for videos. |
| `templates\voice_tag.wav` | Optional: your own spoken watermark for previews (not committed). |

**Edit only if you know why:**

| file | why care is needed |
|---|---|
| `RUN\brief.yaml` | Changes affect the next stages (for example a new `language`). Lyrics already written are not rewritten. |
| `RUN\run.json` | Deleting a stage from `"stages"` makes `resume` redo it. Keep it valid JSON. |
| `data\acestep_space_map.yaml` | Only when the HF Space changed. Update it from `space-info` output. |
| `notebooks\colab_generate.py` | Used by both local and Colab. After a change run `python scripts\build_colab_notebook.py` and `python -m pytest`. |

**Never edit by hand:**

| file | why |
|---|---|
| `notebooks\acestep_colab.ipynb` | Built by `scripts\build_colab_notebook.py`. A test checks that it matches the script. |
| `RUN\job.json` | Takes and seeds are checked against it when importing Colab takes. Editing it breaks the check and makes the run impossible to reproduce. |
| `RUN\takes\meta.json` | Written by the generator. The report reads it. |
| `RUN\scores.csv`, `scores.json`, `report.md`, `qa.json` | Overwritten by the next run of the command anyway. |
| `RUN\transcripts\*.json` | Cached whisper output, keyed by the audio hash. To force a fresh transcript, **delete** the file. Don't edit it. |
| `RUN\archive\` | Old takes from earlier generations. Delete it when you no longer need them. |
| `.venv\`, `acestep-venv\`, `model_cache\` | Installed or downloaded content. Reinstall instead of editing. |
