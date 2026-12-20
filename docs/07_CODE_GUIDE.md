# Code guide

This page is for reading and changing the code. All program code is in `paattu\` (about 5,100 lines). The ACE-Step generator is `notebooks\colab_generate.py`.

## The big picture

- The command-line app is built with **Typer** (a library that turns Python functions into commands) and prints tables with **Rich**.
- Briefs and presets are checked with **pydantic** (a library that checks data against a class definition and gives clear errors).
- Audio work is done by calling **ffmpeg** as a separate program (`subprocess`), plus `soundfile`/`pyloudnorm` for loudness.
- Heavy imports (whisper, gradio_client) are done **inside** functions, so `python -m paattu --help` starts fast.
- `cli.py` registers `doctor`, `presets` and `new-brief`. At its last line it imports `cli_pipeline.py`, which registers the other commands on the same `app`.

## How the modules call each other

### Part 1: commands and the modules they use

```mermaid
flowchart LR
    main[__main__.py] --> cli[cli.py<br/>doctor, presets, new-brief]
    cli --> clip[cli_pipeline.py<br/>lyrics, generate, score,<br/>listen, pick, deliver, make,<br/>resume, report, runs,<br/>local-test,<br/>space-info]
    cli --> clis[cli_speed.py<br/>server, batch]
    clip --> lyr[lyrics.py<br/>lyrics_qa.py]
    clip --> gen[generate.py]
    clip --> sco[score.py<br/>listen.py]
    clip --> fin[post.py, preview.py<br/>video.py, report.py,<br/>deliver.py]
    clip --> runs[runs.py]
    clis --> server[server.py]
```

`cli_speed.py` also calls the functions of `cli_pipeline.py` (for `batch`), and `generate.py` sends jobs to `server.py` when the worker runs.

### Part 2: helpers and the generator

```mermaid
flowchart LR
    gen[generate.py] --> lyrics[lyrics.py]
    gen --> timings[timings.py]
    gen -- subprocess --> cg[colab_generate.py<br/>in acestep-venv]
    server[server.py] -- folder queue --> cg
    gen -- gradio_client --> space[(HF Space)]
    cg --> ace[(ACE-Step 1.5)]
    lyrics --> tamil[tamil.py]
    qa[lyrics_qa.py] --> tamil
    score[score.py] --> tamil
    video[video.py] --> tamil
    video --> score
    score --> audio[audio.py]
    post[post.py] --> audio
    preview[preview.py] --> audio
    video --> audio
    runs[runs.py] --> brief[brief.py] --> presets[presets.py]
```

`config.py` (settings and paths) is used by almost every module, so it is not drawn.

## Module by module

### `__main__.py`

Makes `python -m paattu` work. It calls `config.setup_console()` (UTF-8 output) and then runs the Typer `app`.

### `config.py`: settings and hardware

| name | what it does |
|---|---|
| `ROOT`, `PRESETS_DIR`, `RUNS_DIR`, ... | Fixed paths inside the repo. |
| `WORKSPACE` | The folder **above** the repo (`F:\AI automation\paattu-studio`). The ACE-Step defaults are relative to it. |
| `GENERATOR_SCRIPT` | Path of `notebooks\colab_generate.py`. |
| `acestep_root()`, `acestep_python()`, `model_cache()` | ACE-Step paths, from `.env` or the defaults next to the repo. |
| `music_backend()` | `MUSIC_BACKEND`, default `local`. |
| `LENGTH_SECONDS` | `intro` 15, `short` 60, `full` 180. |
| `QB_*` | Quality-bar numbers: recall 0.70, -14 LUFS ±1, true peak -1.0, silence 2.0 s. |
| `env(name, default)` | Reads a setting, trimmed. |
| `GPUInfo`, `detect_gpu()` | GPU name and VRAM from `nvidia-smi`, and whether torch CUDA works in `.venv`. Cached. |
| `whisper_settings()` | Picks the whisper size, device and number format. |
| `ffmpeg_ok()` | ffmpeg and ffprobe on PATH? |
| `setup_console()` | Switches stdout/stderr and the Windows console to UTF-8 (code page 65001). |

`.env` is loaded when `config.py` is first imported.

### `brief.py`: the brief

| name | what it does |
|---|---|
| `Brief` | pydantic model of a brief. Validators trim text, drop blank memories, check the preset exists, and (in `_check`) fill defaults and enforce the vocal-song rules. |
| `Brief.preset_obj` | The loaded `Preset`. |
| `Brief.instrumental`, `target_seconds`, `effective_bpm`, `structure`, `slug` | Handy derived values. `slug` is like `birthday-priya`. |
| `slugify(text)` | Makes a safe ASCII folder name. |
| `load_brief(path)`, `save_brief(brief, path)` | Read/write YAML (UTF-8, Tamil kept as is). |

### `presets.py`: presets

| name | what it does |
|---|---|
| `SECTION_TAGS` | The 7 allowed section names. Used by presets and lyrics QA. |
| `Preset` | pydantic model of a preset file. |
| `Preset.structure_for(length)` | The section list for `intro`/`short`/`full`. |
| `load_preset(name)`, `list_preset_names()`, `load_all()` | Read `presets\*.yaml`. A preset exists simply by having a file there. |

### `runs.py`: run folders and stages

| name | what it does |
|---|---|
| `STAGES` | `["lyrics", "approved", "generate", "score", "pick"]`. |
| `Run` | A run folder. Properties give each file path (`lyrics_ta`, `job_file`, `takes_dir`, `final_dir`, ...). |
| `Run.takes()`, `Run.take(n)` | List the takes / get `take_0n.wav`. |
| `Run.read_json`, `Run.write_json` | JSON helpers (UTF-8, Tamil kept). |
| `Run.mark_stage`, `unmark_stages_from`, `set_flag`, `flag` | Edit `run.json`. |
| `Run.completed_stages()` | Stages from `run.json` **plus** stages inferred from files. |
| `Run.last_stage()`, `next_stage()` | For `runs`, `report` and `resume`. |
| `create_run(brief, src)` | Makes `runs\<YYYYMMDD-HHMMSS>_<slug>\`, saves `brief.yaml` and `brief.source.yaml`. |
| `open_run(ref)` | Finds a run by path, name, or unique part of the name. |
| `Run.missing_takes()` | Take numbers in `job.json` that have no wav yet (resume makes only these). |
| `Run.archive_outputs(replace)` | Moves takes, transcripts, scores, report, `lyric_timing.json` and `final\` to `archive\<time>\` (or deletes them), and clears `verdict`/`ratings`/`picked` from `run.json`. |
| `quote_path(p)`, `short_ref(run)` | Paths quoted when they contain spaces; the shortest unique id (`115951`) for "Next:" hints. |
| `list_runs()`, `latest_run()` | Sorted by folder name (= by time). |

### `lyrics.py`: lyrics

| name | what it does |
|---|---|
| `Lyrics` | Result: `tamil`, `tanglish`, `name_tamil`, `title`, `backend`, `raw`. |
| `build_prompt(brief)` | The full LLM prompt: brief, structure with line counts, 8 rules, the `SHORT_RULES` block for short songs, optional style sample, JSON output format. |
| `manual_reason()` | Why manual mode was chosen ("LYRICS_BACKEND=manual" or "no LLM key found"), for the paste message. |
| `few_shot_example(brief)` | Reads `templates\lyrics\<preset>.txt` for 4 presets. |
| `RESPONSE_TEMPLATE` | The `#` comment block written into a new `response.txt`. |
| `strip_comments`, `has_content` | Ignore `#` lines. |
| `detect_script(text)` | `tamil` or `tanglish` by counting letters. |
| `parse_response(text)` | Understands JSON, the `=== TANGLISH ===` split, the old `TAMIL:`/`TANGLISH:` blocks, or a single script. |
| `pasted_junk(text)` | Returns an explanation when the reply is really the prompt ("You are a Tamil lyricist", a `RULES` line) or text copied from a terminal (`PS F:\...>`, `python -m paattu`, a Traceback); `parse_response` then refuses it. |
| `_gemini`, `_groq`, `_ollama` | One HTTP call each (with `httpx`). They return the reply text. |
| `BACKENDS`, `available_backends()`, `choose_backend()` | Which backends have a key / are running. |
| `generate_lyrics(brief, out_dir, backend, wait_for_paste)` | Writes `prompt.txt`, tries backends in order, saves `response.txt`, returns `Lyrics`. The manual backend calls `wait_for_paste`. |
| `lyrics_from_raw(raw)` | Parse + clean (normalises tags like `[Verse 1]`). |
| `save_lyrics(...)` | Writes `lyrics.ta.txt`, `lyrics.tanglish.txt`, `lyrics.json`. Deletes a stale file for a missing script. |
| `model_lyrics(brief, ta, tl, i)` | Which script take `i` sings (see `language`). |

### `lyrics_qa.py`: lyrics checks

| name | what it does |
|---|---|
| `QAReport` | `errors`, `warnings`, `stats`, `ok`. |
| `run_qa(...)` | All checks. It's pure: text in, report out. Easy to test. |
| `check_sections` | Tag rules and structure warning. |
| `count_name` | Counts the name in lines (Tamil: substring; Latin: word start). |
| `line_balance` | Syllable spread per section. |
| `MAX_LINE_SYLLABLES`, `SHORT_MAX_LYRIC_SECTIONS` | 10 and 3: the long-line and short-song warnings in `run_qa(..., length=)`. |
| `english_ratio` | Share of Latin-letter words not in the allowlist. |
| `load_phrases` | Reads `banned_phrases.txt` / `english_allowlist.txt`. |
| `qa_run(run, brief)` | Runs `run_qa` on a run folder and writes `qa.json`. |

### `tamil.py`: Tamil text helpers

| name | what it does |
|---|---|
| `normalize(text)` | Unicode NFC, removes zero-width characters and punctuation, lower case. |
| `tokens`, `lyric_lines` | Words; sung lines only (no tags, blanks or `(directions)`). |
| `syllables_tamil`, `syllables_latin`, `syllables` | Syllable counts (Tamil letters, or Latin vowel groups). |
| `parse_sections(text)` | `[(tag, [lines])]`. Lines before any tag get the tag `""`. |
| `transliterate_name(latin)` | Guesses Tamil spellings of an English-letter name (`Karthik` → `கார்த்திக்`, ...). A small rule table, up to 256 variants. |
| `romanize(text)`, `phonetic_key(word)`, `latin_keys(text)` | Tamil → Latin letters (காலை → kaalai), and simple sound keys for comparing Tanglish with a Tamil transcript. |
| `LENIENT_MAP`, `lenient(text)` | The sound-alike folding table (ள/ழ→ல, ண/ந→ன, ற→ர, long vowels → short) for lenient recall. |

### `generate.py`: music backends

| name | what it does |
|---|---|
| `DEFAULT_MODEL` | `local`: `acestep-v15-turbo`. `hf_space` and `colab`: `acestep-v15-xl-turbo`. |
| `caption_for(brief, clarity)` | Style tags + mood + voice (+ `CLARITY_TAGS` with `--clarity`), de-duplicated, at most 512 characters. |
| `clarity_bpm(bpm)` | 90 % of the tempo, rounded. |
| `to_model_tags(text)` | `[verse]` → `[Verse]`, `[inst]` → `[Instrumental]`, a blank line between sections. |
| `ensure_structure_intro` | Adds `[intro]` if the preset starts with one and the lyrics don't. |
| `build_job(..., bpm, clarity)` | The `job.json` dictionary. Seeds are `base_seed + i`. Records `bpm_source` (flag / brief / preset) and `clarity`. |
| `HFSpaceBackend` | Calls the Space with `gradio_client`. Argument names come from `data\acestep_space_map.yaml` (`build_kwargs`). |
| `LocalBackend` | Runs the generator script in the ACE-Step venv (details below), or sends the job to the running worker (`server.py`). Records timings in `model_cache\timings.json`. |
| `ColabBackend` | Does nothing but say "export only". `job.json` is the export. |
| `local_env()`, `local_command()` | The environment and command line for the subprocess. |
| `probe_local()` | Runs the script with `--probe` for `doctor`. |
| `model_cached()` | Are the 2B turbo, VAE, text encoder and LM folders in `model_cache\checkpoints`? |
| `find_takes_zip`, `read_zip_meta`, `validate_meta`, `import_takes` | Colab zip import with safety checks. |
| `BACKENDS`, `get_backend(name)`, `backend_status()` | Choose a backend. |
| `run_generation(run, job, backend)` | Writes `job.json`, generates, writes `job.json` again (with results). |
| `space_api()` | For `space-info`. |

### `audio.py`: measurements

| name | what it does |
|---|---|
| `run_ffmpeg(args)`, `probe(path)`, `duration(path)` | Run ffmpeg / ffprobe. Raise `FFmpegError` with the ffmpeg message on failure. |
| `integrated_lufs(path)` | Loudness with pyloudnorm. |
| `true_peak_db(path)` | True peak from ffmpeg `ebur128`. |
| `clip_ratio(path)` | Share of samples at ≥ 0.999. |
| `silences(path)`, `max_inner_silence(...)` | ffmpeg `silencedetect`. Inner gaps only. |
| `AudioMetrics`, `analyze(path)` | All of the above in one object. |

### `score.py`: ranking

| name | what it does |
|---|---|
| `WEIGHTS` | recall 0.35, name 0.15, silence 0.20, clipping 0.15, duration 0.10, loudness 0.05. |
| `word_recall`, `name_heard` | Fuzzy matching with RapidFuzz. |
| `loudness_score`, `clipping_score`, `silence_score`, `duration_score`, `weighted_total` | The maths from [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md). |
| `whisper_model()`, `transcribe(path)` | faster-whisper, loaded once. Tamil, word time stamps, beam size 5. |
| `audio_sha1`, `transcript_path`, `get_transcript(run, take)` | Cached in `transcripts\<sha1>_<size>.json`. |
| `TakeScore`, `score_audio`, `score_run`, `write_scores` | Score every take (strict + lenient recall; Tanglish-only runs in `latin` mode), sort, write CSV/JSON. |
| `rating_value`, `rank_rows`, `ranked(run, rows)` | Your `listen` ratings: rated takes first, auto score breaks ties. |

### `post.py`: mastering

| name | what it does |
|---|---|
| `Tags` | Title, artist, album, comment, year, as ffmpeg `-metadata` arguments. |
| `trim_silence`, `apply_fades` | ffmpeg `silenceremove` (start and, reversed, end) and `afade`. |
| `loudnorm_measure`, `loudnorm_apply`, `normalize` | Two-pass ffmpeg `loudnorm` to -14 LUFS / -1.5 dBTP, linear mode, plus one correction pass if needed. |
| `to_mp3` | 320 kbps LAME MP3 with ID3v2.3 tags. |
| `master(src, out_dir, tags, name)` | trim → fade → normalise → `name.wav` (24-bit) + `name.mp3`. |
| `demucs_available`, `split_stems`, `rebalance` | Optional demucs vocal split and vocal level change. |

### `preview.py`

`make_preview(src, dst, ..., chorus_at)`: 20 s from the first chorus (`chorus_at`, from `video.chorus_start`) or about 25 % into the song, fades, a beep (1 kHz, 0.35 s) or `templates\voice_tag.wav` every 6 s from 0.5 s, a limiter, 96 kbps MP3. `default_start()` picks the start point.

### `video.py`

| name | what it does |
|---|---|
| `ensure_font()` | Downloads Noto Sans Tamil Regular/Bold to `assets\fonts\` once. |
| `align_lines(lines, words, total)` | Matches each lyric line to a stretch of whisper words, in order (never going backwards). |
| `_fill_gaps`, `_typical_line` | Spreads unmatched lines evenly between matched ones. Unmatched lines at the start are put just before the first matched line, one typical line length each (the median start-to-start time of neighbouring matched lines), so they don't show during the intro. |
| `build_timed_lines` | Adds the Tanglish sub-line, shifts times by the trimmed lead silence, shows each line 0.15 s early. |
| `build_ass(...)` | Writes an ASS subtitle file with Main/Sub/Title styles. |
| `render_video(...)` | ffmpeg: background (colour or picture) + subtitles + audio → H.264 MP4 at 30 fps. |
| `render_videos(run, take_n, audio)` | Both formats. |
| `lyric_texts(run, brief)`, `timed_lines_for(...)` | Which lyrics are shown (works with only Tanglish), and the timing cached in `lyric_timing.json` by audio hash. |
| `first_chorus_start`, `chorus_start(run, take_n, audio)` | When the first matched `[chorus]` line starts, for the preview. |

### `report.py`

| name | what it does |
|---|---|
| `quality_bar(row, instrumental, mastered)` | The PASS/FAIL checks as `(name, value, ok)`. |
| `verdict(checks)` | PASS if nothing failed and at least one check applied. |
| `generation_section(run)` | The "Generation" part from `takes\meta.json`. |
| `write_report(run, scores, final, picked)` | Writes `report.md` and saves the verdict. |
| `save_verdict`, `annotate_scores`, `run_verdict` | The verdict in `run.json` and per take in `scores.json`; old runs get it derived once. |
| `lenient_would_pass(row)` | Strict recall < 70 % ≤ lenient. |
| `report_result(run)` | The short result for `runs`, from `run.json["verdict"]`. |

### `deliver.py`

| name | what it does |
|---|---|
| `build_delivery(run)` | Makes `RUN\deliver\` (rebuilt each time): copies `final.mp3`, both videos, the lyrics and `preview.mp3`, writes the two messages. Raises `FileNotFoundError` when there is no `final\final.mp3`. Returns a `Delivery` with `copied` and `missing` file names. |
| `whatsapp_message(brief, files)` | The after-payment message in Tanglish: the file list and `LICENCE_LINE`. |
| `preview_message(brief)` | The before-payment message that goes with `preview.mp3`. |

### `server.py`, `timings.py`, `listen.py`

| name | what it does |
|---|---|
| `server.start`, `stop`, `status`/`describe` | Start the worker (detached, `colab_generate.py --serve`), stop it with a flag file (or kill with `--force`), show its state. |
| `server.is_running`, `is_idle` | Process alive **and** heartbeat younger than 30 s; idle = a model is loaded. |
| `server.submit`, `wait_done`, `cancel` | Queue a job, follow its log until `done\<id>.json` appears, ask it to stop after the current take. |
| `timings.record_meta`, `estimate`, `eta_text` | Append take/load times from `meta.json`; median time of recent takes of a similar length (else seconds per second of music × duration), + median load → "ETA ~ N min". |
| `listen.play`, `ask_rating`, `parse_rating` | Open a wav in the default player; ask 1–5 (Enter skips). |

### `cli.py`, `cli_pipeline.py` and `cli_speed.py`

Each command is a function with `@app.command()`. The real work is in `do_lyrics`, `do_generate`, `do_score`, `do_pick` and `continue_pipeline`, so `make` and `resume` reuse the same code as the single commands. Other important helpers:

| name | what it does |
|---|---|
| `approve_lyrics(...)` | The QA + approval loop (`y` / `r` / `q`, `--yes`, `--override-qa`). |
| `write_lyrics_into(run, brief)` | Parses an existing `response.txt`, or calls `generate_lyrics`. |
| `resume_on_stop(run)` | A `with` block that prints the `resume` command when something fails or you press Ctrl+C. |
| `continue_pipeline(run, ...)` | Runs every stage that is not done yet. Used by `make` and `resume`. Makes only the missing takes when a batch stopped part-way. |
| `do_listen(run, top)` | Plays and rates takes, re-ranks, rewrites the report. |
| `cmd_for`, `print_next`, `eta_line` | Paste-ready "Next:" hints; the ETA line. |
| `batch` (in `cli_speed.py`) | Phase 1 lyrics/approval for all, phase 2 generation through the worker, phase 3 scoring + summary. |
| `_fail(msg)` | Prints a red `ERROR:` and exits with code 1. |
| `ask(label, default)`, `typed_enter(text)` (in `cli.py`) | Every question in `new-brief` and the approval question go through `ask`, which refuses a typed "Enter" ("Enter", "Enter (happy)") and says to press the key. "entertaining" is still a valid answer. |
| `_ask_tamil_name(latin)` (in `cli.py`) | Blank Tamil name → shows 3 guesses from `tamil.transliterate_name` and saves the chosen one as `tamil_name`. |
| `_wait_for_paste(prompt, response, open_editor)` | Manual lyrics: shows the run id in big digits (`big_text`, `show_run_id`), opens this run's `prompt.txt` / `response.txt` (`--open`, default on), and refuses a reply that `lyrics.pasted_junk` flags (the prompt itself, or terminal text such as `PS F:\...>`). |
| `print_play_summary(run)` | End of `pick` / `make`: the paths of `final.mp3`, `preview.mp3`, `video_9x16.mp4`, a reminder to rate, and the `deliver` command. |

---

## The ACE-Step subprocess call

**Why a subprocess and a separate venv?** ACE-Step 1.5 needs torch with CUDA (about 4 GB of packages) and pins versions of gradio, numpy and typer that clash with paattu's. If both lived in one venv, installing one could break the other. So paattu never imports ACE-Step. It starts a **second Python** (the one in `acestep-venv`) that runs `notebooks\colab_generate.py`, and the two only exchange files.

**The same script runs on Colab**, so local and Colab takes are made in exactly the same way.

What `LocalBackend.generate(job, takes_dir)` does:

1. Checks that the venv, the ACE-Step checkout and a GPU exist.
2. Writes the job to `RUN\takes\_job.json`.
3. Builds the command (`local_command`):

   ```
   F:\AI automation\paattu-studio\acestep-venv\Scripts\python.exe
       F:\...\Main_content\notebooks\colab_generate.py  RUN\takes\_job.json
       --out RUN\takes  --zip ""  --cache F:\...\model_cache  --project-root F:\...\ACE-Step-1.5
   ```

4. Builds the environment (`local_env`). Every cache and temp folder points into `model_cache` (`HF_HOME`, `HF_HUB_CACHE`, `ACESTEP_CHECKPOINTS_DIR`, `TMP`, `TEMP`, `TORCH_HOME`, ...). `PYTHONIOENCODING=utf-8` keeps Tamil in the log readable. `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` reduces wasted GPU memory.
5. Starts the process with its working folder set to `model_cache` (ACE-Step writes scratch files into the working folder).
6. Reads its output line by line. **Every** line goes into `RUN\local_generate.log`. Only important lines (starting with `take `, `loading `, `GPU:`, `ERROR`, ...) are printed on screen.
7. When it ends: reads `takes\meta.json`, copies the GPU / VRAM / fallback facts into `job.json` under `generation`, and converts each take to 48 kHz 16-bit stereo with ffmpeg.
8. If no take was made, raises `GenerationError` with the last 12 log lines.

What `colab_generate.py` does inside the ACE-Step venv:

1. Loads and checks the job (`load_job`).
2. Reads the GPU (`gpu_info`): name, VRAM, compute capability (7.5 for the GTX 1650).
3. Picks the number format (`choose_dtype`): bfloat16 on GPUs older than Ampere (compute < 8).
4. Picks the models to try (`model_plan`): XL only with 15 GB+ VRAM, the 2B turbo always as fallback.
5. Picks load options (`init_options`): under 7 GB of VRAM, everything is offloaded to the CPU, with int8 weights.
6. Says what it will download (`print_download_plan`), then loads the model (`AceStepEngine`).
7. Generates each take (`run_job`). If a take fails:
   - NaN output → reload once in float32;
   - out of memory → walk the `LADDER`: `fewer_steps` (8 → 4), `shorter` (×0.75, at least 20 s), `more_offload` (VAE on CPU, save-memory mode), `smaller_model`. Each step is used once per job and stays on for the next takes;
   - any other error → the take is skipped.
8. Frees GPU memory between takes. Writes `meta.json`. Exit code 0 if at least one take was made, 1 if none, 2 for a bad job file or no GPU.

Useful flags for testing the script by hand (in the ACE-Step venv): `--probe` (health JSON), `--dry-run` (plan only, no GPU), `--only 1,3` (only some takes), `--vram-gb 4` (pretend VRAM size), `--dtype`, `--serve DIR` (persistent worker), `--idle-minutes N`.

### The persistent worker (`--serve`)

`python -m paattu server start` runs the same script as `colab_generate.py --serve model_cache\server`. The `serve()` loop:

1. Writes `server.json` (pid, state, model, heartbeat). A background thread refreshes the heartbeat every 5 s, also during a long take.
2. Watches `queue\` for `<id>.json` requests (`{"job", "out_dir", "only"}`), oldest first, and moves the one it takes to `running\`.
3. `serve_request` loads the model only if none is loaded or a different one is asked for, then runs `run_job` (the same OOM ladder) with a cancel check before every take (`cancel\<id>`). Its log goes to `logs\<id>.log`, which the client follows. Meta is merged like a normal run (`load_seconds` is 0 when the model was already loaded).
4. Writes `done\<id>.json` (`done`, `cancelled` or `error`). A bad request never stops the worker.
5. Stops on the `stop` flag file, or after `--idle-minutes` without work.

---

## Tests

```powershell
python -m pytest                  # all tests, about 1 minute
python -m pytest tests\test_lyrics_qa.py        # one file
python -m pytest -k name                         # tests whose name contains "name"
python -m pytest -x                              # stop at the first failure
```

No GPU, no internet, no ACE-Step and no API keys are needed. LLM calls, the Space and the ACE-Step subprocess are replaced with fakes ("mocks"). Audio tests make sine-wave files with ffmpeg, so **ffmpeg must be on PATH**, or those tests are skipped.

| file | what it tests |
|---|---|
| `conftest.py` | Shared helpers: sine/padded/clipped wav fixtures, good Tamil/Tanglish sample lyrics, a fake ACE-Step probe (so tests never start the real venv). |
| `test_brief.py` | Brief loading, defaults, validation errors, slug. |
| `test_presets.py` | All presets load, structures per length, bad sections rejected. |
| `test_lyrics.py` | Prompt rules, reply parsing, backend fallback, manual mode, `model_lyrics`. |
| `test_lyrics_qa.py` | Every QA rule, syllable counting, normalisation. |
| `test_fixes.py` | Fixes from the first real run: `tamil_name`, transliteration, punctuation, reply formats, approval loop (`y`/`r`/`q`), stage inference, resume, `report`/`runs`. |
| `test_generate.py` | Model tags, `build_job` seeds/scripts, caption, Space argument mapping, takes import. |
| `test_local.py` | Local backend: env, command line, model cache check, subprocess with a fake script, `doctor` rows. |
| `test_colab.py` | `colab_generate.py` without a GPU: arguments, job checks, model plan, OOM ladder, NaN fallback, meta/zip, import validation, notebook cells, embedded copy = file, no secrets in the notebook. |
| `test_score_math.py` | Recall, name check, sub-scores, weighted total, inner silence. |
| `test_audio_post.py` | Analysis, mastering hits -14 LUFS, preview length/bitrate/watermark, rebalance. |
| `test_video_report.py` | ASS times, line alignment, gap filling, quality bar. |
| `test_cli.py` | `--help`, `presets`, `doctor`, invalid brief. |
| `test_m1_fixes.py` | v0.2 fixes: transcript/timing cache by hash, archive and `--replace`, Tanglish-only scoring and videos, short ids and quoted hints, partial takes and resume of missing takes, verdict in `run.json`, `new-brief` re-asking, requirements/.env/notebook checks, manual-mode message. |
| `test_m3_tamil.py` | Tamil default, short-song prompt and QA warnings, `--bpm`/`--clarity`, lenient matching (with the docs/06 transcript), `listen` ratings and ranking, chorus-start preview. |
| `test_m4_speed.py` | Worker loop with a fake engine (model reuse, reload, cancel, stop, idle timeout, bad requests), client liveness, LocalBackend routing, `batch`, ETA maths. |
| `test_v021.py` | v0.2.1: typed "Enter" refused, Tamil name guesses, த for an initial D, big run id, pasted prompt / terminal text refused, `--open`, `deliver` folder and messages, play summary, the real bpm in the report, subtitle timing of unmatched opening lines (with the times of run 115951). |
| `test_ratings_make.py` | The rating step inside `make`: typed ratings are saved, and `Rate again?` when nothing was saved. |
| `test_docs.py` | docs/03's option reference matches `--help`. |
| `test_docs_commands.py` | Every command, option, file path and link written in the docs really exists; the version number is current. |
| `test_docs_pdf.py` | The beginner chapters come first. Links between docs become anchors; `build_docs_pdf.py` writes a non-empty PDF and HTML with drawn diagrams (skipped without Edge or Chrome). |

---

## Recipes

### Add a new preset

1. Copy a similar file in `presets\`, for example `presets\melody.yaml` → `presets\devotional.yaml`. The file name is the preset name.
2. Edit it:

   ```yaml
   description: Calm Tamil devotional song
   style_tags: "tamil devotional, bhajan, harmonium, mridangam, temple bells, peaceful, spiritual"
   bpm: 84
   structure: [intro, verse, chorus, verse, chorus, outro]
   default_length: short
   instrumental: false
   ```

   Use only the 7 allowed section names. Don't name real singers, composers or films in `style_tags`.
3. Optional: add `templates\lyrics\devotional.txt` as a style sample, and map it in `few_shot_example()` in `paattu\lyrics.py` (the mapping is a small dictionary there).
4. Check it: `python -m paattu presets` should list it.
5. Run `python -m pytest`. The test `test_all_presets_present_and_valid` checks that the 10 standard presets exist and that every preset loads, so a broken new file fails the tests. Optionally add your preset name to `EXPECTED` in `tests\test_presets.py`.

### Add a new music backend

Example: a backend that calls some other ACE-Step server.

1. In `paattu\generate.py`, add a class with a `name`, an `available()` method that returns `(ok, message)`, and a `generate(job, out_dir)` method that returns a list of `take_XX.wav` paths:

   ```python
   @dataclass
   class MyServerBackend:
       name: str = "myserver"

       def available(self) -> tuple[bool, str]:
           url = config.env("MYSERVER_URL")
           return bool(url), f"server {url}" if url else "MYSERVER_URL not set"

       def generate(self, job: dict, out_dir: Path) -> list[Path]:
           out = []
           for take in job["takes"]:
               audio = ...  # call your server with job["caption"], take["lyrics"], take["seed"], ...
               out.append(to_wav(audio, take_path(out_dir, take["index"])))
           return out
   ```

   Use `to_wav()` so every take is 48 kHz 16-bit stereo. Raise `GenerationError` with a clear message on failure.
2. Register it: add `"myserver": MyServerBackend` to `BACKENDS`, and add the name to `AUTO_ORDER` so `doctor` shows it.
3. Optional: a default model in `DEFAULT_MODEL`.
4. Update the `--backend` help texts in `cli_pipeline.py` (`generate`, `make`, `resume`).
5. Add the new setting to `.env.example` and to [04_SETUP_AND_CONFIG.md](04_SETUP_AND_CONFIG.md).
6. Add a test in `tests\test_generate.py` with a fake server (`monkeypatch`), and run `python -m pytest`.

Only add backends whose model licence allows selling the output (see [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md)).

### Add a new CLI command

Example: `python -m paattu takes RUN`, to list the takes of a run with their seeds.

1. In `paattu\cli_pipeline.py`, add:

   ```python
   @app.command("takes")
   def takes_cmd(run: str = typer.Argument(..., help="Run folder (path, name, or unique part)")) -> None:
       """List the takes of RUN with their seeds and scripts."""
       try:
           r = open_run(run)
       except FileNotFoundError as e:
           _fail(str(e))
       job = r.read_json(r.job_file)
       seeds = {t["index"]: t for t in job.get("takes", [])}
       for f in r.takes():
           t = seeds.get(int(f.stem.split("_")[-1]), {})
           console.print(f"{f.name}  seed {t.get('seed', '-')}  {t.get('script', '')}")
   ```

   - The function name doesn't matter. The string in `@app.command("...")` is the command name.
   - The docstring becomes the help text.
   - `typer.Argument` = a required value, `typer.Option` = a `--flag`.
   - Use `_fail()` for errors and `console.print()` for output.
2. Check it: `python -m paattu --help` and `python -m paattu takes --help`, then `python -m paattu takes 115951`.
3. Add a test, for example in `tests\test_cli.py`, using `typer.testing.CliRunner` like the existing tests.
4. Document it in [03_COMMANDS.md](03_COMMANDS.md).

### Where Tamil is fixed in the code

English songs need changes in these places (planned, see [11_ROADMAP.md](11_ROADMAP.md#english-songs)):

| place | what is fixed today |
|---|---|
| `generate.py`, `caption_for` | adds "tamil vocals, tamil lyrics" |
| `generate.py`, `build_job` | sends `vocal_language` = `ta` |
| `score.py`, `transcribe` | whisper's `language` is `ta` |
| `score.py`, `score_run` | lyrics in English letters are compared with a romanised Tamil transcript |
| `lyrics.py`, `build_prompt` | asks for Tamil and Tanglish |
| `brief.py`, `Language` | allows `tamil`, `tanglish` and `both` only |

### After changing the docs

The Markdown files in `docs\` are the source. After you change one, or a command's help text, run:

```powershell
python scripts\gen_command_docs.py     # only if a --help text changed
python scripts\build_docs_pdf.py       # rebuilds docs\paattu-studio-guide.pdf and .html
```

`build_docs_pdf.py` needs Microsoft Edge (or Chrome) and the packages `websocket-client` and `pypdf` (both in `requirements.txt`). It first runs all the tests, so it takes about two minutes. With `--no-tests` (a quick draft) it takes less than one. The three beginner chapters are listed in `FRONT_DOCS` in the script; the numbered docs are found by their names.

### After changing `notebooks\colab_generate.py`

```powershell
python scripts\build_colab_notebook.py
python -m pytest tests\test_colab.py
```

The notebook embeds a copy of the script, and a test fails if they differ. The notebook first downloads the script from GitHub, from the branches in `GITHUB_BRANCHES` in `scripts\build_colab_notebook.py` (only `main` now). It uses its embedded copy if that fails. The old `rebuild-v0.1` branch still exists on GitHub but is no longer used: its `colab_generate.py` is the same as main's, so it can be deleted. So **push** your change (to `main`) before using Colab.
