# Commands

Every command has the form:

```powershell
python -m paattu <command> [arguments] [--options]
```

Run them from `F:\AI automation\paattu-studio\Main_content` with the `.venv` turned on (see [00_START_HERE.md](00_START_HERE.md)). `python -m paattu --help` lists the commands, and `python -m paattu <command> --help` shows the options of one command. Everything on this page was checked against `--help` of the real program.

There are 13 commands:

| command | one-line job |
|---|---|
| [`doctor`](#doctor) | Check that the PC is ready. |
| [`presets`](#presets) | List the music styles. |
| [`new-brief`](#new-brief) | Answer questions and get a brief file. |
| [`lyrics`](#lyrics) | Make a run folder and write the lyrics. |
| [`generate`](#generate) | Make the music takes. |
| [`score`](#score) | Rank the takes. |
| [`pick`](#pick) | Master one take and make preview + videos. |
| [`make`](#make) | All of the above in one go. |
| [`resume`](#resume) | Continue a stopped run. |
| [`report`](#report) | Print a run's report. |
| [`runs`](#runs) | List recent runs. |
| [`local-test`](#local-test) | Make one test take on your GPU. |
| [`space-info`](#space-info) | Show the HF Space API (for maintenance). |

## How to name a run (the RUN argument)

Many commands take a `RUN` argument. You can give:

- the full path: `"F:\AI automation\paattu-studio\Main_content\runs\20261216-123731_birthday-priya"` (quotes needed because of the space);
- the folder name: `20261216-123731_birthday-priya`;
- **any part of the name that matches only one run**: `123731`.

Careful: `priya` does **not** work on your PC right now, because three runs contain "priya":

```
ERROR: run 'priya' not found; ambiguous: ['20261216-114311_birthday-priya', '20261216-123451_birthday-priya',
'20261216-123731_birthday-priya']
```

Use the time part (`123731`), which is unique.

---

## doctor

**What it does:** checks Python, ffmpeg, your GPU, the ACE-Step venv, the model cache, whisper settings, API keys, which lyrics and music backends are available, demucs, the Tamil font, and the terminal encoding.

**When:** after setup, after changing `.env`, or when something fails and you don't know why.

**Options:**

| option | meaning |
|---|---|
| `--probe` / `--no-probe` | Default `--probe`: starts the ACE-Step venv once (about 20 s) to check torch, CUDA and the ACE-Step import. `--no-probe` skips that and is fast. |

**Example:**

```powershell
python -m paattu doctor --no-probe
```

**Example output (your PC, shortened):**

```
│ python                  │ OK     │ 3.11.9 (F:\AI automation\paattu-studio\Main_content\.venv\Scripts\python.exe) │
│ ffmpeg/ffprobe          │ OK     │ on PATH                                                          │
│ gpu                     │ OK     │ NVIDIA GeForce GTX 1650 4096 MB                                  │
│ torch in .venv          │ --     │ not installed (fine: generation uses the separate ACE-Step venv) │
│ MUSIC_BACKEND           │ OK     │ local                                                            │
│ ACE-Step venv           │ OK     │ F:\AI automation\paattu-studio\acestep-venv\Scripts\python.exe   │
│ ACE-Step checkout       │ OK     │ F:\AI automation\paattu-studio\ACE-Step-1.5                      │
│ ACE-Step probe          │ --     │ skipped (--no-probe)                                             │
│ model cached (2B turbo) │ OK     │ yes                                                              │
│ whisper                 │ OK     │ model=small device=cpu compute=int8                              │
│ GROQ_API_KEY            │ OK     │ set                                                              │
│ HF_TOKEN                │ OK     │ set                                                              │
│ lyrics backends         │ OK     │ groq, manual                                                     │
│ music: local            │ OK     │ NVIDIA GeForce GTX 1650 4096 MB, venv acestep-venv, model cached │
│ demucs (stems)          │ --     │ optional, see requirements-gpu.txt                               │
│ terminal                │ OK     │ stdout encoding utf-8                                            │
```

`OK` = fine. `--` = optional or not used. `MISSING` = needs fixing.

**Common problems:**

| you see | fix |
|---|---|
| `ffmpeg/ffprobe MISSING` | Install ffmpeg (`winget install Gyan.FFmpeg`) and open a **new** PowerShell window. |
| `ACE-Step venv MISSING` | Build it (see [04_SETUP_AND_CONFIG.md](04_SETUP_AND_CONFIG.md)) or fix `ACESTEP_VENV` in `.env`. |
| `torch CUDA (ACE-Step venv) MISSING` | The ACE-Step venv has a CPU-only torch, or the NVIDIA driver is too old. See [08_TROUBLESHOOTING.md](08_TROUBLESHOOTING.md). |
| `model cached -- no: downloads ~10 GB` | Not an error. The first generation downloads the weights. |
| `VRAM ... GB free now (close browsers/Discord to free more)` | Close Chrome, Discord and the NVIDIA overlay before generating. |

---

## presets

**What it does:** prints a table of all presets: name, BPM, default length, instrumental yes/no, structure and style tags.

**When:** choosing a preset for a brief.

**Example:**

```powershell
python -m paattu presets
```

**Example output (shortened):**

```
│ name            │ bpm │ default │ instr │ structure                      │ style tags                    │
│ birthday        │ 110 │ short   │       │ intro verse chorus verse       │ tamil pop, birthday           │
│                 │     │         │       │ chorus bridge chorus outro     │ celebration, upbeat, ...      │
│ jingle          │ 116 │ intro   │ yes   │ intro inst outro               │ instrumental jingle, tamil... │
```

All presets are explained in [05_BRIEFS_PRESETS_LYRICS.md](05_BRIEFS_PRESETS_LYRICS.md).

---

## new-brief

**What it does:** asks you questions one by one and saves the answers as `briefs\<preset>-<name>.yaml`.

**When:** for a new customer, if you'd rather answer questions than write YAML.

**Example:**

```powershell
python -m paattu new-brief
```

**Example session:**

```
Presets: birthday, creator_intro, family, folk_fusion, jingle, kuthu, lofi, love, melody, reel_background
Preset [birthday]:
Recipient name: Divya
Name in Tamil script, e.g. பிரியா (optional, blank = auto): திவ்யா
Pronunciation hint [Divya]: DIV-yaa
Occasion [birthday]: 30th birthday
Relationship (to the buyer) [friend]: sister
Memory 1: childhood cycle rides in Madurai
Memory 2: her first salary treat
Memory 3: late night terrace chats
Mood [happy]:
Language (tamil/tanglish/both) [both]:
Vocal (male/female) [female]:
Length (intro/short/full) [short]:
BPM override (blank = preset):
Saved F:\AI automation\paattu-studio\Main_content\briefs\birthday-divya.yaml
```

Press **Enter** to accept the value in `[brackets]`. For an instrumental preset it asks only for title, use and mood.

**Common problems:**

| you see | fix |
|---|---|
| `Unknown preset. Choose from [...]` | Type one of the listed names exactly. |
| `ERROR: 1 validation error for Brief ... language` | Type exactly `tamil`, `tanglish` or `both`. Run `new-brief` again. |
| A crash with `ValueError: invalid literal for int()` at the BPM question | Type a number, or leave it blank. |

Tip: don't put real singer, composer or film names in memories or moods. See [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md).

---

## lyrics

**What it does:** makes a **new** run folder from a brief, writes the lyrics (LLM or manual paste), runs lyrics QA, and opens the lyrics files in Notepad.

**When:** you want to check and edit the lyrics before making music. (`make` does this too, as its first step.)

**Arguments and options:**

| item | meaning |
|---|---|
| `BRIEF` (required) | Path to the brief YAML. |
| `--backend` | `auto` (default), `gemini`, `groq`, `ollama` or `manual`. `auto` uses `LYRICS_BACKEND` from `.env`. If that is also `auto`, the first available backend wins. |
| `--open` / `--no-open` | Open the lyrics files in the default editor afterwards (default: open). |
| `--no-preview-text` | Print the file paths instead of the lyric text (useful when Tamil prints badly). |

**Example:**

```powershell
python -m paattu lyrics briefs\example_birthday.yaml
python -m paattu lyrics briefs\example_birthday.yaml --backend groq
```

**Example output (manual mode, shortened):**

```
Run folder: F:\AI automation\paattu-studio\Main_content\runs\20261216-123731_birthday-priya

Manual lyrics mode (no LLM key found).
1. Open ...\prompt.txt and paste it into any free chatbot.
2. Paste the reply into ...\response.txt below the # example lines and save.
   Accepted: JSON {"tamil", "tanglish"}, Tamil + '=== TANGLISH ===' + Tanglish, or only one script.
   Or write the lyrics straight into lyrics.ta.txt / lyrics.tanglish.txt in the run folder.

Press Enter when response.txt (or a lyrics file) is saved:
Lyrics written by manual: lyrics.ta.txt, lyrics.tanglish.txt
  warn  tamil: structure ['verse', 'chorus', 'verse', 'chorus', 'outro'] differs from preset ['intro', 'verse', 'chorus', 'outro'] (an instrumental [intro] will be added at generation)
  warn  tanglish: [outro] #5 uneven syllables [5, 10] (spread 5); fix:
      ( 5) Priya... vaazhga vaazhga
      (10) Indha naal pol ennaalum santhosham
Lyrics QA passed
Edit the lyrics files if needed; QA re-runs automatically before generation.

Next: python -m paattu generate F:\AI automation\...\20261216-123731_birthday-priya  (or: python -m paattu resume "...")
```

Note: the "Next: ... generate" hint prints the path **without quotes**. Because of the space in "AI automation", copy the **resume** command from that line instead, or type the short name: `python -m paattu generate 123731`.

(The prompt says "no LLM key found" even when you have a key but chose manual. It just means manual mode is in use.)

**Common problems:**

| you see | fix |
|---|---|
| `ERROR: invalid brief ...` | Fix the field named in the message. See [05_BRIEFS_PRESETS_LYRICS.md](05_BRIEFS_PRESETS_LYRICS.md). |
| `response.txt has no lyrics yet (only # comment lines).` | Paste the reply **below** the `#` lines and **save** the file before pressing Enter. |
| `ERROR: could not parse lyrics response ...` | The format is not recognised. See [08_TROUBLESHOOTING.md](08_TROUBLESHOOTING.md). |
| `Lyrics QA FAILED` | Read the red `ERROR` lines, edit the lyrics files, and let `generate` re-check them. |

---

## generate

**What it does:** checks the lyrics with QA again (you may have edited them), builds `job.json`, and makes N takes with ACE-Step.

**When:** after `lyrics`, or to make new takes for a run (for example with other seeds).

**Arguments and options:**

| item | meaning |
|---|---|
| `RUN` (required) | Run folder (path, name or unique part). |
| `--takes N` | Number of takes, 1 to 8. Default 4. On the GTX 1650 each 60 s take is about 6 to 10 minutes. |
| `--backend` | `auto` (default = `MUSIC_BACKEND` in `.env`, which is `local`), `local`, `hf_space` or `colab`. |
| `--seed N` | Base seed. Take 1 uses N, take 2 uses N+1, and so on. Random if left out. Use the same seed to reproduce a take. |
| `--model NAME` | ACE-Step model. Default: `acestep-v15-turbo` (2B) locally, `acestep-v15-xl-turbo` on hf_space and Colab. |
| `--steps N` | Inference steps. Default 8 (right for turbo models). |
| `--import FILE` | Import `takes.zip` from the Colab notebook instead of generating. |
| `--override-qa` | Continue even if lyrics QA has errors (recorded in the report). |
| `--no-preview-text` | Print file paths instead of lyric text. |

**Examples:**

```powershell
python -m paattu generate 123731 --takes 2
python -m paattu generate 123731 --takes 2 --seed 1535865473     # same seeds as before
python -m paattu generate 123731 --backend hf_space --takes 2
python -m paattu generate 123731 --backend colab                 # only writes job.json
python -m paattu generate 123731 --import takes.zip              # after Colab
```

**Example output (your real run, shortened):**

```
Lyrics QA passed
Backend local: NVIDIA GeForce GTX 1650 4096 MB, venv acestep-venv, model cached
Caption: tamil pop, birthday celebration, upbeat, acoustic guitar, tabla, claps, bright, joyful, catchy chorus, happy, clear female tamil vocals, tamil lyrics
Model acestep-v15-turbo; 2 takes, seeds 1535865473..1535865474, 60 s, 110 bpm
Generating on this PC (first run downloads ~10 GB of weights; full log: ...\local_generate.log)
job 20261216-123731_birthday-priya: 2 takes, 60 s, 110 bpm, steps 8
GPU: NVIDIA GeForce GTX 1650 4.3 GB (compute 7.x) -> model plan: acestep-v15-turbo; options {'offload_to_cpu': True, 'offload_dit_to_cpu': True, 'quantization': 'int8_weight_only', 'compile_model': False}, dtype bfloat16
model weights already cached in F:\AI automation\paattu-studio\model_cache\checkpoints (no download)
loaded acestep-v15-turbo in 407s (dtype torch.bfloat16)
take 1/2 (take_01, seed 1535865473, tamil) started: acestep-v15-turbo, 8 steps, 60 s
take 1/2 done in 629s, VRAM peak 3.5 GB -> take_01.wav
take 2/2 (take_02, seed 1535865474, tanglish) started: acestep-v15-turbo, 8 steps, 60 s
take 2/2 done in 383s, VRAM peak 3.7 GB -> take_02.wav
2/2 takes generated in 24.0 min, VRAM peak 3.7 GB
  + takes\take_01.wav
  + takes\take_02.wav

Next: python -m paattu score F:\AI automation\...\20261216-123731_birthday-priya
```

Notice the model takes almost 7 minutes (407 s) just to load before the first take.

**Important:** generating again **deletes the old takes** of that run (the local generator clears `takes\take_*.wav` first). Copy them somewhere if you want to keep them.

**Common problems:**

| you see | fix |
|---|---|
| `QA has errors. Continue? [y]es-anyway / [r]e-check after editing / [q]uit` | Fix the lyrics and press `r`, or `y` to continue anyway. |
| `local backend not ready: ACE-Step venv missing` | Set up the venv, or use `--backend hf_space` / `--backend colab`. |
| `CUDA out of memory on take_01; fallback: inference steps 8 -> 4` | Not an error: the automatic fallback is working. |
| `local generation produced no takes (exit 1). Last log lines: ...` | Read `local_generate.log`. Usually memory: close apps and retry. See [08_TROUBLESHOOTING.md](08_TROUBLESHOOTING.md). |
| `Space call failed for take 1: ... ZeroGPU quota` | Space quota used up. Wait, or use local / Colab. |
| `job.json not found: generate with --backend colab first so the zip can be checked` | `--import` needs the `job.json` that the Colab export wrote. |

---

## score

**What it does:** transcribes each take with whisper, measures loudness, peak, silence and length, scores each take 0 to 100, prints a ranked table, and writes `scores.csv`, `scores.json` and `report.md`.

**When:** after `generate`. Running it again is cheap: whisper transcripts are cached in `transcripts\`.

**Example:**

```powershell
python -m paattu score 123731
```

**Example output (your real run):**

```
                                ranked takes
│ # │ take    │ score │ seed       │ script   │ recall │ name │ LUFS  │ TP   │ silence │ dur │ bar  │
│ 1 │ take_01 │ 84.8  │ 1535865473 │ tamil    │ 59%    │ yes  │ -15.0 │ -0.9 │ 0.0s    │ 60s │ FAIL │
│ 2 │ take_02 │ 75.0  │ 1535865474 │ tanglish │ 33%    │ yes  │ -15.8 │ -0.5 │ 0.0s    │ 60s │ FAIL │
Wrote scores.csv, report.md

Next: python -m paattu pick 20261216-123731_birthday-priya 1
```

Both say FAIL because recall is below 70 %. What that means and what to do is in [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md). On CPU, whisper takes about 1 to 2 minutes per minute of audio.

**Common problems:**

| you see | fix |
|---|---|
| `ERROR: no takes in ...\takes` | Run `generate` first. |
| Very slow on the first run | Whisper downloads its `small` model (about 500 MB) once. |

---

## pick

**What it does:** masters the take you choose (trim, fades, -14 LUFS), writes `final.wav` and `final.mp3`, makes `preview.mp3`, copies the lyrics, renders the two lyric videos, and rewrites `report.md` with the final PASS/FAIL.

**When:** after `score`, once you have listened to the takes.

**Arguments and options:**

| item | meaning |
|---|---|
| `RUN` (required) | Run folder. |
| `TAKE` (required) | Take number: `2` means `take_02.wav`. |
| `--video` / `--no-video` | Render the lyric videos (default yes). Video rendering adds a few minutes. |
| `--stems` / `--no-stems` | Use demucs to split vocals and music. Writes `instrumental.wav/.mp3`. Needs demucs installed. |
| `--vocal-gain DB` | With `--stems`: change the voice level, for example `2` (louder) or `-2` (quieter). Default 0. |
| `--background FILE` | Picture for the video background (JPG/PNG). It is scaled and cropped to fit. |

**Examples:**

```powershell
python -m paattu pick 123731 1
python -m paattu pick 123731 1 --background assets\backgrounds\cake.jpg
python -m paattu pick 123731 2 --no-video
python -m paattu pick 123731 1 --stems --vocal-gain 2
```

**Example output (shape):**

```
  + final.wav, final.mp3
  + preview.mp3
  + video_9x16.mp4
  + video_16x9.mp4

Final: -14.0 LUFS, -1.5 dBTP, 58.9 s -> FAIL
Report: F:\AI automation\paattu-studio\Main_content\runs\20261216-123731_birthday-priya\report.md
```

**Common problems:**

| you see | fix |
|---|---|
| `ERROR: ...\take_03.wav not found. Takes: ['take_01.wav', 'take_02.wav']` | Use a take number from the list. |
| `demucs not installed - skipping stems` | Install demucs (see [04_SETUP_AND_CONFIG.md](04_SETUP_AND_CONFIG.md)), or skip `--stems`. |
| `video skipped: could not download Noto Sans Tamil` | Needs internet once. Or put `NotoSansTamil-Regular.ttf` in `assets\fonts\` yourself. |
| `note: no lyric line matched the transcript; lines are spread evenly` | The video still works, but the timing is a guess. Check it before sending. |

---

## make

**What it does:** the whole pipeline in one command: new run folder → lyrics → **pause for your approval** → generate → score → top 3 → **pick** → master, preview, videos.

**When:** the normal way to make a song.

**Options:**

| option | meaning |
|---|---|
| `BRIEF` (required) | Brief YAML file. |
| `--takes N` | 1 to 8, default 4. |
| `--backend` | Music backend, as in `generate`. |
| `--lyrics-backend` | Lyrics backend, as `--backend` in `lyrics`. |
| `--seed N` | Base seed. |
| `--video` / `--no-video` | Lyric videos (default yes). |
| `--stems` / `--no-stems` | demucs stems (default no). |
| `--background FILE` | Video background picture. |
| `--yes`, `-y` | No questions: approves the lyrics if QA passes, and picks the best take automatically. If QA has errors it **stops**, unless you also pass `--override-qa`. |
| `--override-qa` | Continue even if lyrics QA has errors. |
| `--no-preview-text` | Print file paths instead of lyrics. |

`make` has no `--model`, `--steps` or `--vocal-gain`. For those, use the single-stage commands.

**Examples:**

```powershell
python -m paattu make briefs\example_birthday.yaml --takes 2
python -m paattu make briefs\example_love.yaml --takes 2 --background assets\backgrounds\beach.jpg
python -m paattu make briefs\example_instrumental.yaml --no-video
python -m paattu make briefs\example_birthday.yaml --takes 2 --yes --lyrics-backend groq
```

**Example output (shape):**

```
Run F:\...\runs\20261216-150102_birthday-priya; done: nothing yet
...lyrics...
Approve lyrics? [y]es / [r]e-check after editing / [q]uit [y]:
...generation...
...ranked takes...
──────────── Top 3 ────────────
...table...
Pick take number [1]:
  + final.wav, final.mp3
  + preview.mp3
  + video_9x16.mp4
  + video_16x9.mp4
Final: -14.0 LUFS, -1.6 dBTP, 59.2 s -> PASS
Done. Outputs in F:\...\runs\20261216-150102_birthday-priya\final
```

If it stops at any point, it prints:

```
Resume with: python -m paattu resume "F:\AI automation\paattu-studio\Main_content\runs\20261216-150102_birthday-priya"
```

**Common problems:** the same as `lyrics`, `generate`, `score` and `pick`. Every `make` creates a **new** run folder. To continue an old run, use `resume`, not `make`.

---

## resume

**What it does:** continues a run from its last completed stage, using the files already in the folder. It skips what is done (see [01_HOW_IT_WORKS.md](01_HOW_IT_WORKS.md)). If the lyrics files are missing but `response.txt` has a reply, it parses that.

**When:** a run stopped (you pressed `q`, QA errors with `--yes`, a crash, a closed window, Space quota), or after Colab finished.

**Options:** the same as `make`, plus:

| option | meaning |
|---|---|
| `RUN` (required) | Run folder (instead of a brief). |
| `--import FILE` | Import `takes.zip` from Colab, then continue with score and pick. |
| `--lyrics-backend` | Used only if the lyrics are still missing. |

**Examples:**

```powershell
python -m paattu resume 123731                         # your real run: goes straight to pick
python -m paattu resume 123731 --yes                   # auto-pick the best take
python -m paattu resume 123731 --override-qa           # QA errors, continue anyway
python -m paattu resume 123731 --backend colab         # write job.json for Colab, then stop
python -m paattu resume 123731 --import takes.zip      # after Colab; also looks in Downloads
```

**Example output (your real run):**

```
Run F:\AI automation\paattu-studio\Main_content\runs\20261216-123731_birthday-priya; done: lyrics, approved, generate, score
Scores already in scores.json
──────────── Top 3 ────────────
...table...
Pick take number [1]:
```

**Common problems:**

| you see | fix |
|---|---|
| `ERROR: run 'priya' not found; ambiguous: [...]` | Use a unique part, such as `123731`. |
| `Already picked take 1; outputs in ...` | The run is finished. To pick another take, use `pick RUN N`. |
| `takes.zip belongs to run 'X', not 'Y'` | You imported the zip into the wrong run. Use the command the message prints. |
| `takes.zip was made from an older job.json of this run` | In Colab, upload the **current** `job.json` and generate again. |

---

## report

**What it does:** prints `report.md` of a run. With no RUN it uses the **latest** run (the newest folder name). If there is no report yet, it shows the lyrics QA result and the next stage.

**Examples:**

```powershell
python -m paattu report            # latest run
python -m paattu report 123731
python -m paattu report 123451     # a run that stopped before lyrics were pasted
```

**Example output (a run with no report yet):**

```
No report.md yet for 20261216-123451_birthday-priya (stage: created).
Next stage: lyrics. Continue with: python -m paattu resume "F:\...\runs\20261216-123451_birthday-priya"
```

---

## runs

**What it does:** lists recent runs, newest first, with the last completed stage and the result.

**Options:** `--limit N` (default 15).

**Example:**

```powershell
python -m paattu runs
```

**Example output (your PC):**

```
│ run                                                 │ stage   │ result            │
│ 20261216-123731_birthday-priya                      │ score   │ FAIL (pre-master) │
│ 20261216-123451_birthday-priya                      │ created │ -                 │
│ 20261216-114311_birthday-priya                      │ pick    │ PASS              │
│ 20261216-113023_reel-background-temple-morning-reel │ pick    │ PASS              │
```

Result values: `PASS` / `FAIL` (final master), `PASS (pre-master)` / `FAIL (pre-master)` (scored, not picked), `QA ok` / `QA FAIL` / `QA FAIL (overridden)` (lyrics only), `-` (nothing yet).

---

## local-test

**What it does:** makes **one** instrumental take on your GPU and prints how long it took and the peak VRAM. It does not create a run folder. The output goes to `F:\AI automation\paattu-studio\model_cache\local_test\takes\`.

**When:** after setting up the ACE-Step venv, or after a driver update, to check that local generation works.

**Options:**

| option | meaning |
|---|---|
| `--duration N` | Seconds of music, 10 to 240. Default 30. |
| `--steps N` | Inference steps. Default 8. |
| `--seed N` | Default 42. |

**Example:**

```powershell
python -m paattu local-test
python -m paattu local-test --duration 15 --steps 4
```

**Example output (measured on your PC on 2026-12-16):**

```
OK F:\AI automation\paattu-studio\model_cache\local_test\takes\take_01.wav
Generation 534 s (wall clock incl. model load 977 s), VRAM peak 3.47 GB on NVIDIA GeForce GTX 1650
```

---

## space-info

**What it does:** connects to the Hugging Face Space and prints its API (every endpoint and argument).

**When:** only if the `hf_space` backend breaks because the Space changed. You then compare the output with `data\acestep_space_map.yaml` and update the argument names there.

**Options:** `--space ID` (default: `ACESTEP_SPACE` from `.env`, or `ACE-Step/Ace-Step-v1.5`).

**Example:**

```powershell
python -m paattu space-info
```

**Example output (shape):**

```
Client.predict() Usage Info
---------------------------
Named API endpoints: ...
 - predict(..., api_name="/generation_wrapper") -> ...
    Parameters:
     - [Textbox] param_4: str ...
Argument mapping lives in F:\...\data\acestep_space_map.yaml.
```

**Common problems:** `ERROR: could not reach Space: ...`. Check your internet connection, or the Space is asleep or down. Try again later.

---

## Running the tests

This is not a paattu command, but you will use it:

```powershell
python -m pytest
```

Expected: `167 passed`. No GPU and no internet needed. See [07_CODE_GUIDE.md](07_CODE_GUIDE.md).
