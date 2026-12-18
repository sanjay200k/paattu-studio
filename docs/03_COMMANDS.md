# Commands

Every command has the form:

```powershell
python -m paattu <command> [arguments] [--options]
```

Run them from `F:\AI automation\paattu-studio\Main_content` with the `.venv` turned on (see [00_START_HERE.md](00_START_HERE.md)). `python -m paattu --help` lists the commands, and `python -m paattu <command> --help` shows the options of one command. The [option reference](#option-reference-generated-from---help) at the end of this page is generated from `--help` of the real program by `python scripts/gen_command_docs.py`, so it is always exact.

There are 16 commands (`server` has three sub-commands):

| command | one-line job |
|---|---|
| [`doctor`](#doctor) | Check that the PC is ready. |
| [`presets`](#presets) | List the music styles. |
| [`new-brief`](#new-brief) | Answer questions and get a brief file. |
| [`lyrics`](#lyrics) | Make a run folder and write the lyrics. |
| [`generate`](#generate) | Make the music takes. |
| [`score`](#score) | Rank the takes. |
| [`listen`](#listen) | Play the top takes and rate them 1–5 (rated takes rank first). |
| [`pick`](#pick) | Master one take and make preview + videos. |
| [`make`](#make) | All of the above in one go. |
| [`resume`](#resume) | Continue a stopped run. |
| [`batch`](#batch) | Many briefs: all lyrics first, then unattended generation and scoring. |
| [`server`](#server) | `start` / `stop` / `status` of the worker that keeps ACE-Step loaded. |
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

**Example session (real output, 17 Dec 2026):**

```
Presets: birthday, creator_intro, family, folk_fusion, jingle, kuthu, lofi, love, melody, reel_background
Preset (birthday/creator_intro/family/folk_fusion/jingle/kuthu/lofi/love/melody/reel_background) [birthday]:
Recipient name: Divya
Name in Tamil script, e.g. பிரியா (optional, blank = auto): திவ்யா
Pronunciation hint [Divya]: DIV-yaa
Occasion [birthday]: 30th birthday
Relationship (to the buyer) [friend]: sister
Memory 1: childhood cycle rides in Madurai
Memory 2: her first salary treat
Memory 3: late night terrace chats
Mood [happy]:
Language (tamil/tanglish/both) [tamil]: maybe
'maybe' is not valid. Choose one of: tamil, tanglish, both
Language (tamil/tanglish/both) [tamil]:
Vocal (male/female) [female]:
Length (intro/short/full) [short]:
BPM override (40-220, blank = preset):
Saved F:\AI automation\paattu-studio\Main_content\briefs\birthday-divya.yaml
Next: python -m paattu make "F:\AI automation\paattu-studio\Main_content\briefs\birthday-divya.yaml" --takes 2
```

Press **Enter** to accept the value in `[brackets]`. The default language is `tamil`. For an instrumental preset it asks only for title, use, mood, length and BPM. The file name is `<preset>-<name>.yaml`. A brief with the same name is overwritten.

**Common problems:**

| you see | fix |
|---|---|
| `'xyz' is not valid. Choose one of: ...` | Type one of the listed words. It asks again. |
| `Enter a number from 40 to 220 or leave it blank.` | At the BPM question, type a number or press Enter. |
| `This can't be empty.` | The name, title and the three memories are required. |
| `That brief is not valid: ... Let's go through the questions again.` | The answers together broke a rule of the brief. Read the message and answer again. |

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

Manual lyrics mode (LYRICS_BACKEND=manual)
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

Next: python -m paattu generate 123731  or  python -m paattu resume 123731
```

The "Next:" hints use the run's short id, so you can copy them as they are. The first line says why manual mode is used: `Manual lyrics mode (LYRICS_BACKEND=manual)` (your `.env`), `Manual lyrics mode (--lyrics-backend manual)`, `Manual lyrics mode (the LLM backends failed: ...)` with the reason, or `Manual lyrics mode (no LLM key found)` only when no key is set.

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
| `--takes N` | Number of takes, 1 to 8. Default 4. On the GTX 1650 each 60 s take is about 2 to 3 minutes with other apps closed, up to 10 when RAM is short (see the ETA line). |
| `--backend` | `auto` (default = `MUSIC_BACKEND` in `.env`, which is `local`), `local`, `hf_space` or `colab`. |
| `--seed N` | Base seed. Take 1 uses N, take 2 uses N+1, and so on. Random if left out. Use the same seed to reproduce a take. |
| `--model NAME` | ACE-Step model. Default: `acestep-v15-turbo` (2B) locally, `acestep-v15-xl-turbo` on hf_space and Colab. |
| `--steps N` | Inference steps. Default 8 (right for turbo models). |
| `--import FILE` | Import `takes.zip` from the Colab notebook instead of generating. |
| `--override-qa` | Continue even if lyrics QA has errors (recorded in the report). |
| `--no-preview-text` | Print file paths instead of lyric text. |
| `--replace` | Delete the previous takes, transcripts, scores and `final\` instead of archiving them. |
| `--bpm N` | Tempo for this generation (40–220). Overrides the brief and the preset. Saved in `job.json` (`bpm_source: flag`). |
| `--clarity` | Clearer words: the tempo is lowered by 10 % and the caption gets "clear diction, slow vocal delivery, vocals upfront". Ignored for instrumentals. |

**Examples:**

```powershell
python -m paattu generate 123731 --takes 2 --clarity               # 110 bpm preset -> 99 bpm
python -m paattu generate 123731 --takes 2 --bpm 100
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

Next: python -m paattu score 123731
```

Notice the model takes almost 7 minutes (407 s) just to load before the first take. Start the worker once with `python -m paattu server start` and later runs skip that (see [`server`](#server)).

Since v0.2 the output also has an **ETA** line before generating, made from your own past timings (`model_cache\timings.json`), for example `ETA ~ 17 min (load 7 + 2 x 5.0 min, from 4 past takes)`.

**Regenerating keeps the old takes:** before new takes are made, the old `takes\take_*.wav`, `takes\meta.json`, `transcripts\`, `scores.*`, `report.md`, `lyric_timing.json` and `final\` are moved to `RUN\archive\<YYYYmmdd-HHMMSS>\`, and the path is printed. `--replace` deletes them instead.

**If only some takes were made** (a failed take, Ctrl+C, a Space error), the takes that finished are kept and the command says which are missing. `python -m paattu resume RUN` then makes **only the missing takes**, with the same seeds and lyrics, on every backend.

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

**When:** after `generate`. Running it again is cheap: whisper transcripts are cached in `transcripts\`, keyed by the audio's hash (a regenerated take is always transcribed again).

**Example:**

```powershell
python -m paattu score 123731
```

**Example output (your real run, scored again with v0.2 on 18 Dec 2026):**

```
                                          ranked takes
┌───┬─────────┬───────┬────────────┬──────────┬────────┬─────────┬──────┬───────┬──────┬─────────┬─────┬──────┐
│ # │ take    │ score │ seed       │ script   │ recall │ lenient │ name │ LUFS  │ TP   │ silence │ dur │ bar  │
├───┼─────────┼───────┼────────────┼──────────┼────────┼─────────┼──────┼───────┼──────┼─────────┼─────┼──────┤
│ 1 │ take_01 │ 86.3  │ 1535865473 │ tamil    │ 59%    │ 63%     │ yes  │ -15.0 │ -0.9 │ 0.0s    │ 60s │ FAIL │
│ 2 │ take_02 │ 77.0  │ 1535865474 │ tanglish │ 36%    │ 38%     │ yes  │ -15.8 │ -0.5 │ 0.0s    │ 60s │ FAIL │
└───┴─────────┴───────┴────────────┴──────────┴────────┴─────────┴──────┴───────┴──────┴─────────┴─────┴──────┘
Wrote scores.csv, report.md

Next: python -m paattu listen 123731  or  python -m paattu pick 123731 1
```

- `recall` is **strict** recall: the share of lyric words whisper heard exactly. The bar uses it.
- `lenient` forgives sound-alike letters. It is used for ranking only.
- A `you` column appears after `#` once you rated takes with `listen`.

Both say FAIL because strict recall is below 70 %. What that means and what to do is in [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md). On CPU, whisper takes about 1 to 2 minutes per minute of audio.

**Common problems:**

| you see | fix |
|---|---|
| `ERROR: no takes in ...\takes` | Run `generate` first. |
| Very slow on the first run | Whisper downloads its `small` model (about 500 MB) once. |

---

## listen

**What it does:** plays the top takes of a run one after another in your normal music player, and asks two ratings for each: **clarity** (can you understand the words?) and **overall** (would you send it to the customer?), each 1–5. Press Enter to skip a rating; a wrong answer is asked again. The ratings are saved in `run.json` after every take (Ctrl+C keeps what you rated). Then the takes are ranked again: **rated takes first**, by the average of your two ratings, with the auto score as tie-breaker. `report.md` is rewritten with a "you" column.

**When:** after `score`, before `pick`. `make` and `resume` offer it before the "Pick take number" question.

| option | meaning |
|---|---|
| `RUN` (required) | Run folder (path, name or unique part). |
| `--top N` | How many of the top-ranked takes to play. Default 3. |
| `--take N` | Play only this take (repeat for more: `--take 2 --take 4`). |

```powershell
python -m paattu listen 123731
python -m paattu listen 123731 --take 2
```

**Example output** (the prompts are the real text from the program; the numbers are what you type):

```
Each take opens in your music player. Rate it 1 (bad) to 5 (great); Enter skips.
  clarity = can you understand the words?   overall = would you send this to the customer?

1/2: take_01  "F:\AI automation\paattu-studio\Main_content\runs\20261216-123731_birthday-priya\takes\take_01.wav"
  clarity 1-5: 4
  overall 1-5: 3

2/2: take_02  "F:\AI automation\paattu-studio\Main_content\runs\20261216-123731_birthday-priya\takes\take_02.wav"
  clarity 1-5: 2
  overall 1-5:
...the ranked takes table again, now with a "you" column...

Next: python -m paattu pick 123731 1
```

No takes have been rated on this PC yet, so the docs show no real table with a `you` column.

At the `clarity 1-5:` and `overall 1-5:` prompts, type **only a number** from 1 to 5, or press Enter to skip. Anything else (for example a `python -m paattu ...` command pasted by mistake) is not run. paattu only says `type a number from 1 to 5, or press Enter to skip` and asks again. Press Enter to skip, or Ctrl+C to stop (ratings already given are kept). Then type your command at the normal `PS ...>` prompt.

---

## pick

**What it does:** masters the take you choose (trim, fades, -14 LUFS), writes `final.wav` and `final.mp3`, makes `preview.mp3` (20 s, starting at the **first chorus**, found from whisper's word times; 25 % into the song if the chorus is not found), copies the lyrics, renders the two lyric videos, and rewrites `report.md` with the final PASS/FAIL.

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

**Example output** (the lines the program prints; the numbers change per song):

```
  + final.wav, final.mp3
  + preview.mp3 (starts at the first chorus, 14.2 s)
  + video_9x16.mp4
  + video_16x9.mp4

Final: -14.0 LUFS, -1.5 dBTP, 58.9 s -> PASS
Report: "F:\AI automation\paattu-studio\Main_content\runs\20261216-123731_birthday-priya\report.md"
```

If the chorus is not found, the preview line says `preview.mp3 (starts 25% in; chorus not found)`.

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
| `--replace` | Delete old takes/scores/final instead of archiving them (only matters for `resume`). |
| `--bpm N` | Tempo for the generation, as in `generate`. |
| `--clarity` | 10 % slower + diction tags, as in `generate`. |

`make` has no `--model`, `--steps` or `--vocal-gain`. For those, use the single-stage commands.

**Examples:**

```powershell
python -m paattu make briefs\example_birthday.yaml --takes 2
python -m paattu make briefs\example_birthday.yaml --takes 2 --clarity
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
Listen to the top takes and rate them now? (rated takes rank first) [Y/n]:
──────────── Top 3 ────────────
...table...
Pick take number [1]:
  + final.wav, final.mp3
  + preview.mp3 (starts at the first chorus, 14.2 s)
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

If some takes of the run are missing (a take failed or you stopped the batch), `resume` makes **only the missing takes**, with the same seeds and lyrics from `job.json`, and does not archive anything.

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

## batch

**What it does:** makes many songs with as little waiting at the keyboard as possible, in three phases:

1. **Lyrics + approval for every brief, now.** Each brief gets a run folder and its lyrics (LLM, or the manual paste flow), then the usual QA approval question. This is the only part where you are needed.
2. **Unattended generation.** With the `local` backend, `batch` starts the ACE-Step worker (if it is not running) so the model loads **once** for the whole batch, prints an ETA for all songs, and generates every approved run. A song that fails is logged and the batch goes on. If `batch` started the worker, it stops it at the end (unless `--keep-server`).
3. **Scoring** of every generated run, then a summary table: run, id, status, best take, strict and lenient recall, PASS/FAIL, and the next command (`listen` for vocal songs).

It does not pick or master: listen to each run, then `pick`.

| option | meaning |
|---|---|
| `INPUTS...` (required) | Brief YAML files or globs such as `briefs\*.yaml` (expanded by paattu, so it works in PowerShell), or run ids to continue. |
| `--takes N` | Takes per song, default **2**. |
| `--backend`, `--lyrics-backend` | As in `make`. |
| `--bpm N`, `--clarity` | As in `generate`, for every song. |
| `--yes`, `-y` | Approve lyrics without asking. QA errors still stop that song (it is skipped), unless `--override-qa`. |
| `--override-qa` | Continue even if lyrics QA has errors. |
| `--keep-server` | Leave the worker running at the end if `batch` started it. |

```powershell
python -m paattu batch briefs\order_*.yaml --takes 2
python -m paattu batch briefs\priya.yaml briefs\kavin.yaml --takes 2 --clarity
python -m paattu batch 123731 150102          # continue two stopped runs
```

```
──────────── 1/3 lyrics + approval (2 songs) ────────────
...lyrics + QA + "Approve lyrics?" for each song...
──────────── 2/3 generation (2 songs x 2 takes, unattended) ────────────
Started the ACE-Step worker: the model loads once for the whole batch.
ETA ~ 27 min (load 7 + 4 x 5.0 min, from 4 past takes) (whole batch, longest song length)
...
──────────── 3/3 scoring ────────────
                                   batch summary
│ run                            │ id     │ status │ best    │ recall strict │ lenient │ bar  │ next                           │
│ 20261217-101500_birthday-priya │ 101500 │ scored │ take_02 │ 74%           │ 78%     │ PASS │ python -m paattu listen 101500 │
```

---

## server

**What it does:** runs ACE-Step as a **worker in the background** that keeps the model loaded. Loading the model takes about 6 to 7 minutes on your PC; with the worker running, `generate`, `make`, `resume` and `batch` send their job to it and start generating at once. Without the worker everything works as before (each run loads the model itself).

| command | meaning |
|---|---|
| `server start` | Start the worker in the background (it keeps running when you close the terminal). The model loads with the first job. |
| `server start --wait` | Start and load the model now (a 10 s warm-up take), so the first real job starts at once. |
| `server start --idle-minutes N` | Stop by itself after N idle minutes (default 120; 0 = never), to give the RAM back. |
| `server status` | State (`loading`, `idle`, `busy`), model, uptime, heartbeat age, jobs served, queue. |
| `server stop` | Stop after the current take and free its RAM and VRAM. `--force` kills it at once. |

```powershell
python -m paattu server start --wait
python -m paattu make briefs\priya.yaml --takes 2
python -m paattu server status
python -m paattu server stop
```

**Example output when the worker is not running** (real, 18 Dec 2026):

```
server: stopped
log: F:\AI automation\paattu-studio\model_cache\server\server.log
```

**When it is running**, `server status` prints more lines (the shape is shown here):

```
server: idle (pid 11234)
model: acestep-v15-turbo | dtype bfloat16 | GPU NVIDIA GeForce GTX 1650
up 42 min | heartbeat 2 s ago | jobs served 3
queue: 0 waiting
stops by itself after 120 idle minutes
log: F:\AI automation\paattu-studio\model_cache\server\server.log
```

**Measured on your PC (17 Dec 2026, 60 s instrumental take, 8 steps):**

| | wall clock | of which model load | generating |
|---|---|---|---|
| without the worker (`local-test --duration 60`) | 502 s | 333 s | 132 s |
| `server start --wait` (load + 10 s warm-up take) | about 6.5 min, once | 319 s | 63 s |
| through the warm worker, first job after it sat idle while other programs ran | 285 s | 0 | 283 s |
| through the warm worker, next job | **65 s** | 0 | **63 s** |

So with the worker running, a 2-take song needs about 2 to 5 minutes of generation instead of about 11. The slow "first job after idle" row happens because Windows moves an idle program's memory to the page file when RAM is short (only 0.7 to 1 GB was free); the first take then reads it back from disk.

**Good to know:**

- While it runs, the worker keeps about 10.7 GB of RAM in use (the offloaded model). Stop it when you need the PC for something else, and avoid heavy programs while it waits for jobs.
- It is the same generator script (`notebooks\colab_generate.py --serve`) with the same out-of-memory fallbacks. Its files are in `model_cache\server\` (`server.json`, `queue\`, `done\`, `logs\`, `server.log`).
- Ctrl+C in `generate` while the worker is busy asks it to stop after the current take; the worker itself keeps running.
- If the worker crashed or hung (no heartbeat for 30 s), paattu ignores it and loads the model itself.

---

## report

**What it does:** prints `report.md` of a run. With no RUN it uses the **latest** run (the newest folder name). If there is no report yet, it shows the lyrics QA result and the next stage.

**Examples:**

```powershell
python -m paattu report            # latest run
python -m paattu report 123731
python -m paattu report 123451     # a run that stopped before lyrics were pasted
```

**Example output (your real run 123731, v0.2):**

```
# Run report: 20261216-123731_birthday-priya

- Generated: 2026-12-18 10:18
- Preset: **birthday** | length: short (60 s) | vocal: female | bpm: 110
- For: **Priya** (25th birthday, best friend)
- Backend: local | model: acestep-v15-turbo | base seed: 1535865473

## Generation

- GPU: NVIDIA GeForce GTX 1650 (4.3 GB) | VRAM peak 3.7 GB | total 24.0 min
- take_01: acestep-v15-turbo, 8 steps, 60 s, 629 s to generate, VRAM peak 3.5 GB
- take_02: acestep-v15-turbo, 8 steps, 60 s, 383 s to generate, VRAM peak 3.7 GB

## Takes (ranked)

| take | you | total | seed | script | recall strict | recall lenient | name | LUFS | ... | bar (pre-master) |
|---|---|---|---|---|---|---|---|---|---|---|
| take_01 | - | 86.3 | 1535865473 | tamil | 59% | 63% | yes | -15.0 | ... | FAIL |
| take_02 | - | 77.0 | 1535865474 | tanglish | 36% | 38% | yes | -15.8 | ... | FAIL |

## Status: best take take_01 is **FAIL** (pre-master). Run `python -m paattu pick 20261216-123731_birthday-priya <N>` to master.
```

(Columns `TP dBTP`, `max silence s` and `dur s` are cut here with `...`. The full report is in [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md#reading-reportmd).)

**Example output (a run with no report yet, real):**

```
No report.md yet for 20261216-123451_birthday-priya (stage: created).
Next stage: lyrics. Continue with: python -m paattu resume 123451
```

---

## runs

**What it does:** lists recent runs, newest first, with the last completed stage and the result.

**Options:** `--limit N` (default 15).

**Example:**

```powershell
python -m paattu runs
```

**Example output (your PC, 18 Dec 2026):**

```
                                     recent runs
┌─────────────────────────────────────────────────────┬─────────┬───────────────────┐
│ run                                                 │ stage   │ result            │
├─────────────────────────────────────────────────────┼─────────┼───────────────────┤
│ 20261216-123731_birthday-priya                      │ score   │ FAIL (pre-master) │
│ 20261216-123451_birthday-priya                      │ created │ -                 │
│ 20261216-114311_birthday-priya                      │ pick    │ PASS              │
│ 20261216-113023_reel-background-temple-morning-reel │ pick    │ PASS              │
└─────────────────────────────────────────────────────┴─────────┴───────────────────┘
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

**Example output (measured on your PC on 2026-12-17, other apps closed):**

```
> python -m paattu local-test --duration 30
OK F:\AI automation\paattu-studio\model_cache\local_test\takes\take_01.wav
Generation 135 s (wall clock incl. model load 556 s), VRAM peak 3.47 GB on NVIDIA GeForce GTX 1650

> python -m paattu local-test --duration 60
OK F:\AI automation\paattu-studio\model_cache\local_test\takes\take_01.wav
Generation 132 s (wall clock incl. model load 502 s), VRAM peak 3.50 GB on NVIDIA GeForce GTX 1650
```

The very first run (16 Dec, straight after the download) said `Generation 534 s (wall clock incl. model load 977 s)`. Why it was slower is explained in [04_SETUP_AND_CONFIG.md](04_SETUP_AND_CONFIG.md#step-7-check-then-a-test-take). If the worker (`server start`) is running, `local-test` uses it, so the model load is skipped.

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

Expected: `{{TEST_COUNT}}` (the count when this guide was built), or more after new tests. No GPU and no internet needed. See [07_CODE_GUIDE.md](07_CODE_GUIDE.md).

## Option reference (generated from --help)

This part is written by `python scripts/gen_command_docs.py` from the program itself, so it is always
exact. Do not edit it by hand: change the help text in the code and run the script again.

### batch

<!-- help:batch -->
```text
Usage: python -m paattu batch [OPTIONS] {inputs}...

 Many songs: 1) lyrics + approval for every brief now, 2) unattended generation, 3) scoring +
 summary.

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│ *    inputs...      <list[str]>  Brief YAML files or globs (briefs\*.yaml), or run ids to       │
│                                  continue                                                       │
│                                  [required]                                                     │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --takes                   <int range> [1<=x<=8]     Takes per song [default: 2]                 │
│ --backend                 <str>                     Music backend: auto (= MUSIC_BACKEND,       │
│                                                     default local) | local | hf_space | colab   │
│                                                     [default: auto]                             │
│ --lyrics-backend          <str>                     auto|gemini|groq|ollama|manual              │
│                                                     [default: auto]                             │
│ --bpm                     <int range> [40<=x<=220]  Tempo for every song (overrides briefs and  │
│                                                     presets)                                    │
│ --clarity                 <bool>                    Clearer words: 10% slower + diction tags in │
│                                                     the caption                                 │
│ --yes             -y      <bool>                    Approve lyrics without asking (QA errors    │
│                                                     still stop that song)                       │
│ --override-qa             <bool>                    Continue even if lyrics QA has errors       │
│ --keep-server             <bool>                    Leave the worker running if batch started   │
│                                                     it                                          │
│ --help                    <bool>                    Show this message and exit.                 │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:batch -->

### doctor

<!-- help:doctor -->
```text
Usage: python -m paattu doctor [OPTIONS]

 Check python, ffmpeg, GPU, API keys, the local ACE-Step install and available backends.

┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --probe    --no-probe    <bool>  Start the ACE-Step venv to check torch CUDA + ACE-Step (takes  │
│                                  ~20 s)                                                         │
│                                  [default: probe]                                               │
│ --help                   <bool>  Show this message and exit.                                    │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:doctor -->

### generate

<!-- help:generate -->
```text
Usage: python -m paattu generate [OPTIONS] {run}

 Generate N takes for RUN (previous takes are moved to RUN/archive/<time>/ first).

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│ *    run      <str>  Run folder (path, name, or unique part of the name) [required]             │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --takes                  <int range> [1<=x<=8]     Number of takes (different seeds)            │
│                                                    [default: 4]                                 │
│ --backend                <str>                     auto (= MUSIC_BACKEND, default local) |      │
│                                                    local | hf_space | colab                     │
│                                                    [default: auto]                              │
│ --seed                   <int>                     Base seed (take i uses seed+i). Random if    │
│                                                    omitted.                                     │
│ --model                  <str>                     ACE-Step model (default: 2B turbo locally,   │
│                                                    xl-turbo on hf_space/Colab)                  │
│ --steps                  <int>                     Diffusion steps (turbo: 8) [default: 8]      │
│ --import                 <path>                    Import takes.zip from the Colab notebook     │
│ --override-qa            <bool>                    Continue even if lyrics QA has errors        │
│ --no-preview-text        <bool>                    Print file paths instead of lyric text       │
│ --replace                <bool>                    Delete the previous takes/scores/final       │
│                                                    instead of archiving them                    │
│ --bpm                    <int range> [40<=x<=220]  Tempo for this generation (overrides the     │
│                                                    brief and preset)                            │
│ --clarity                <bool>                    Clearer words: 10% slower and 'clear         │
│                                                    diction, slow vocal delivery, vocals         │
│                                                    upfront' in the caption                      │
│ --help                   <bool>                    Show this message and exit.                  │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:generate -->

### listen

<!-- help:listen -->
```text
Usage: python -m paattu listen [OPTIONS] {run}

 Play the top takes, rate clarity + overall 1-5; rated takes then rank first.

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│ *    run      <str>  Run folder (path, name, or unique part) [required]                         │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --top         <int range> [1<=x<=8]  How many of the top-ranked takes to play [default: 3]      │
│ --take        <list[int]>            Play only these take numbers (repeatable)                  │
│ --help        <bool>                 Show this message and exit.                                │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:listen -->

### local-test

<!-- help:local-test -->
```text
Usage: python -m paattu local-test [OPTIONS]

 Generate one instrumental test take on this PC's GPU and report time + VRAM peak.

┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --duration        <int range> [10<=x<=240]  Seconds of music [default: 30]                      │
│ --steps           <int>                     Inference steps [default: 8]                        │
│ --seed            <int>                     [default: 42]                                       │
│ --help            <bool>                    Show this message and exit.                         │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:local-test -->

### lyrics

<!-- help:lyrics -->
```text
Usage: python -m paattu lyrics [OPTIONS] {brief}

 Generate + QA lyrics for BRIEF into a new run folder.

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│ *    brief      <path>  Brief YAML file [required]                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --backend                         <str>   auto|gemini|groq|ollama|manual [default: auto]        │
│ --open               --no-open    <bool>  Open lyrics in the default editor [default: open]     │
│ --no-preview-text                 <bool>  Print file paths instead of lyric text                │
│ --help                            <bool>  Show this message and exit.                           │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:lyrics -->

### make

<!-- help:make -->
```text
Usage: python -m paattu make [OPTIONS] {brief}

 Full pipeline: lyrics -> approval -> generate -> score -> top 3 -> pick -> outputs.

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│ *    brief      <path>  Brief YAML file [required]                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --takes                              <int range> [1<=x<=8]     [default: 4]                     │
│ --backend                            <str>                     Music backend: auto (=           │
│                                                                MUSIC_BACKEND, default local) |  │
│                                                                local | hf_space | colab         │
│                                                                [default: auto]                  │
│ --lyrics-backend                     <str>                     auto|gemini|groq|ollama|manual   │
│                                                                [default: auto]                  │
│ --seed                               <int>                                                      │
│ --video                --no-video    <bool>                    [default: video]                 │
│ --stems                --no-stems    <bool>                    [default: no-stems]              │
│ --background                         <path>                                                     │
│ --yes              -y                <bool>                    Skip the approval pauses         │
│                                                                (auto-pick the best take)        │
│ --override-qa                        <bool>                    Continue even if lyrics QA has   │
│                                                                errors                           │
│ --no-preview-text                    <bool>                    Print file paths instead of      │
│                                                                lyric text                       │
│ --replace                            <bool>                    Delete old takes/scores/final    │
│                                                                instead of archiving them        │
│ --bpm                                <int range> [40<=x<=220]  Tempo for this generation        │
│                                                                (overrides the brief and preset) │
│ --clarity                            <bool>                    Clearer words: 10% slower and    │
│                                                                'clear diction, slow vocal       │
│                                                                delivery, vocals upfront' in the │
│                                                                caption                          │
│ --help                               <bool>                    Show this message and exit.      │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:make -->

### new-brief

<!-- help:new-brief -->
```text
Usage: python -m paattu new-brief [OPTIONS]

 Interactive questions -> briefs/<slug>.yaml (invalid answers are asked again).

┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --help        <bool>  Show this message and exit.                                               │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:new-brief -->

### pick

<!-- help:pick -->
```text
Usage: python -m paattu pick [OPTIONS] {run} {take}

 Pick TAKE, then master + preview (+ video) into RUN/final/.

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│ *    run       <str>  Run folder (path, name, or unique part) [required]                        │
│ *    take      <int>  Take number, e.g. 2 for take_02.wav [required]                            │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --video         --no-video    <bool>   Render lyric videos [default: video]                     │
│ --stems         --no-stems    <bool>   demucs split: instrumental.wav (+ vocal rebalance)       │
│                                        [default: no-stems]                                      │
│ --vocal-gain                  <float>  Vocal level change in dB when --stems is used            │
│                                        [default: 0.0]                                           │
│ --background                  <path>   Background image for the video                           │
│ --help                        <bool>   Show this message and exit.                              │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:pick -->

### presets

<!-- help:presets -->
```text
Usage: python -m paattu presets [OPTIONS]

 List available presets.

┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --help        <bool>  Show this message and exit.                                               │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:presets -->

### report

<!-- help:report -->
```text
Usage: python -m paattu report [OPTIONS] [run]

 Print report.md of RUN (or of the latest run).

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│   run      <str>  Run folder (default: the latest run)                                          │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --help        <bool>  Show this message and exit.                                               │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:report -->

### resume

<!-- help:resume -->
```text
Usage: python -m paattu resume [OPTIONS] {run}

 Continue RUN from its last completed stage using the files already in the folder.

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│ *    run      <str>  Run folder (path, name, or unique part) [required]                         │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --takes                              <int range> [1<=x<=8]     [default: 4]                     │
│ --backend                            <str>                     Music backend: auto (=           │
│                                                                MUSIC_BACKEND, default local) |  │
│                                                                local | hf_space | colab         │
│                                                                [default: auto]                  │
│ --lyrics-backend                     <str>                     auto|gemini|groq|ollama|manual   │
│                                                                (only if lyrics are missing)     │
│                                                                [default: auto]                  │
│ --seed                               <int>                                                      │
│ --video                --no-video    <bool>                    [default: video]                 │
│ --stems                --no-stems    <bool>                    [default: no-stems]              │
│ --background                         <path>                                                     │
│ --yes              -y                <bool>                    Skip the approval pauses         │
│                                                                (auto-pick the best take)        │
│ --override-qa                        <bool>                    Continue even if lyrics QA has   │
│                                                                errors                           │
│ --no-preview-text                    <bool>                    Print file paths instead of      │
│                                                                lyric text                       │
│ --import                             <path>                    Import takes.zip from the Colab  │
│                                                                notebook, then continue          │
│ --replace                            <bool>                    Delete old takes/scores/final    │
│                                                                instead of archiving them        │
│ --bpm                                <int range> [40<=x<=220]  Tempo for this generation        │
│                                                                (overrides the brief and preset) │
│ --clarity                            <bool>                    Clearer words: 10% slower and    │
│                                                                'clear diction, slow vocal       │
│                                                                delivery, vocals upfront' in the │
│                                                                caption                          │
│ --help                               <bool>                    Show this message and exit.      │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:resume -->

### runs

<!-- help:runs -->
```text
Usage: python -m paattu runs [OPTIONS]

 List recent runs with their last stage and PASS/FAIL.

┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --limit        <int>   How many recent runs to show [default: 15]                               │
│ --help         <bool>  Show this message and exit.                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:runs -->

### score

<!-- help:score -->
```text
Usage: python -m paattu score [OPTIONS] {run}

 Score and rank the takes of RUN (writes scores.csv and report.md).

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│ *    run      <str>  Run folder (path, name, or unique part) [required]                         │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --help        <bool>  Show this message and exit.                                               │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:score -->

### server start

<!-- help:server start -->
```text
Usage: python -m paattu server start [OPTIONS]

 Start the ACE-Step worker in the background; generate/make/batch then use it automatically.

┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --wait                <bool>   Block until the model is loaded (first time ~7 min)              │
│ --idle-minutes        <float>  Stop by itself after this many idle minutes (0 = never)          │
│                                [default: 120.0]                                                 │
│ --help                <bool>   Show this message and exit.                                      │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:server start -->

### server status

<!-- help:server status -->
```text
Usage: python -m paattu server status [OPTIONS]

 Show whether the worker runs, which model it holds, its queue and heartbeat.

┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --help        <bool>  Show this message and exit.                                               │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:server status -->

### server stop

<!-- help:server stop -->
```text
Usage: python -m paattu server stop [OPTIONS]

 Stop the worker (after the current take) and free its RAM and VRAM.

┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --force        <bool>  Kill it now, even mid-take                                               │
│ --help         <bool>  Show this message and exit.                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:server stop -->

### space-info

<!-- help:space-info -->
```text
Usage: python -m paattu space-info [OPTIONS]

 Print the Hugging Face Space API so data/acestep_space_map.yaml can be mapped.

┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --space        <str>   Space id (default: ACESTEP_SPACE or ACE-Step/Ace-Step-v1.5)              │
│ --help         <bool>  Show this message and exit.                                              │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:space-info -->
