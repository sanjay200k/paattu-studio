# Commands

Every command has the form:

```powershell
python -m paattu <command> [arguments] [--options]
```

Run them from `F:\AI automation\paattu-studio\Main_content` with the `.venv` turned on (see [00_START_HERE.md](00_START_HERE.md)). For ready-made steps, use the [recipes](recipes.md). `python -m paattu --help` lists the commands, and `python -m paattu <command> --help` shows the options of one command. The [option reference](#option-reference-generated-from---help) at the end of this page is generated from `--help` of the real program by `python scripts/gen_command_docs.py`, so it is always exact.

There are 17 commands (`server` has three sub-commands):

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
| [`deliver`](#deliver) | Put the files to send and ready WhatsApp messages in `RUN\deliver\`. |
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

- the full path: `"F:\AI automation\paattu-studio\Main_content\runs\20261218-115951_birthday-divya"` (quotes needed because of the space);
- the folder name: `20261218-115951_birthday-divya`;
- **any part of the name that matches only one run**: `115951`.

Careful: `priya` does **not** work on your PC right now, because three runs contain "priya":

```
ERROR: run 'priya' not found; ambiguous: ['20261216-114311_birthday-priya', '20261216-123451_birthday-priya',
'20261216-123731_birthday-priya']
```

Use the time part, such as `123731`, which is unique. `RUN` in an example means: type your own run id here. Be careful with `generate` on a finished song: it makes new takes, and moves the old takes and `final\` to the `archive\` folder of the run. Your first real v0.2 song is `115951` (`20261218-115951_birthday-divya`); most examples on this page use it. Your English song is `220007`.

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

**Example session** (the real program, v0.2.1, 18 Dec 2026, with the answers of the Divya order):

```
Presets: birthday, creator_intro, family, folk_fusion, jingle, kuthu, lofi, love, melody, reel_background
Preset (birthday/creator_intro/family/folk_fusion/jingle/kuthu/lofi/love/melody/reel_background) [birthday]:
Recipient name: Divya
Name in Tamil script, e.g. பிரியா (blank = show guesses):
Guesses for Divya: 1) திவ்யா   2) திவ்ய   3) டிவ்யா
Use guess 1? Enter = yes, 2/3 = that guess, n = none, or type the Tamil spelling:
Pronunciation hint [Divya]: DIV-yaa
Occasion [birthday]: 30th birthday
Relationship (to the buyer) [friend]: sister
Memory 1: Madurai-la cycle ride
Memory 2: first salary treat
Memory 3: terrace-la late night pechu
Mood [happy]: Enter (happy)
Press the Enter key, don't type it. (Typing "Enter" saves the word Enter as your answer.)
Mood [happy]:
Language (tamil/tanglish/both) [tamil]:
Vocal (male/female) [female]:
Length (intro/short/full) [short]:
BPM override (40-220, blank = preset):
Saved F:\AI automation\paattu-studio\Main_content\briefs\birthday-divya.yaml
Next: python -m paattu make "F:\AI automation\paattu-studio\Main_content\briefs\birthday-divya.yaml" --takes 2
```

The brief it saves starts with `recipient_name: Divya` and `tamil_name: திவ்யா`, so lyrics QA checks that exact spelling in every chorus.

- Press the **Enter key** to accept the value in `[brackets]`. Typing the word "Enter" (or "Enter (happy)") is refused at every question that has a default. That mistake happened in a real order: the brief got `mood: Enter (happy)`.
- **Tamil name:** type it in Tamil letters, or leave it blank to see 3 guesses. Press Enter for guess 1, type `2` or `3`, `n` for none, or type the right spelling. For names that start with D, the guess uses த (திவ்யா, தீபா), the usual Tamil spelling.
- The default language is `tamil`. For an instrumental preset it asks only for title, use, mood, length and BPM. The file name is `<preset>-<name>.yaml`. A brief with the same name is overwritten.

**Common problems:**

| you see | fix |
|---|---|
| `Press the Enter key, don't type it.` | You typed "Enter". Press the key. |
| `'xyz' is not valid. Choose one of: ...` | Type one of the listed words. It asks again. |
| `Enter a number from 40 to 220 or leave it blank.` | At the BPM question, type a number or press Enter. |
| `This can't be empty.` | The name, title and the three memories are required. |
| `Type 1-3, n, or the name in Tamil letters.` | At the Tamil-name guess question. |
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
| `--open` / `--no-open` | Open this run's `prompt.txt` and `response.txt` while waiting for a manual paste, and the lyrics files afterwards (default: open). |
| `--no-preview-text` | Print the file paths instead of the lyric text (useful when Tamil prints badly). |

**Example:**

```powershell
python -m paattu lyrics briefs\example_birthday.yaml
python -m paattu lyrics briefs\example_birthday.yaml --backend groq
```

**Example output** (manual mode, v0.2.1; the lines are the real program text for run 115951, the paths are shortened):

```
Run folder: "F:\...\runs\20261218-115951_birthday-divya"  (short id: 115951)

Manual lyrics mode (LYRICS_BACKEND=manual)
┌──────────── THIS RUN ────────────┐
│  █    █   ███  ███  ███   █  │
│ ██   ██   █    █ █  █    ██  │
│  █    █   ███  ███  ███   █  │
│  █    █     █    █    █   █  │
│ ███  ███  ███  ███  ███  ███ │
└──────────────────────────────┘
Run folder: 20261218-115951_birthday-divya
Only use files from the folder whose name has 115951 in it.
1. Open "F:\...\runs\20261218-115951_birthday-divya\prompt.txt" and paste it into any free chatbot.
2. Paste ONLY the chatbot's reply into "F:\...\runs\20261218-115951_birthday-divya\response.txt" below the # lines and save (Ctrl+S).
   Accepted: JSON {"tamil", "tanglish"}, Tamil + '=== TANGLISH ===' + Tanglish, or only one script.
   Never paste the prompt itself or lines copied from this terminal.
   Or write the lyrics straight into lyrics.ta.txt / lyrics.tanglish.txt in the run folder.

Opening prompt.txt and response.txt of THIS run in your default editor...
Press the Enter key when response.txt (or a lyrics file) is saved:
Lyrics written by manual: lyrics.ta.txt
  warn  tanglish: empty (generation uses the other script)
Lyrics QA passed
Edit the lyrics files if needed; QA re-runs automatically before generation.

Next: python -m paattu generate 115951  or  python -m paattu resume 115951
```

For run 115951 only Tamil lyrics were pasted, so the only warning is that there is no Tanglish file. That is fine for `language: tamil`.

If `response.txt` holds the wrong thing, paattu does not go on. It says what was pasted, shows the run id again, and waits:

```
Not accepted: response.txt contains text copied from the PowerShell terminal. Delete everything below the #
lines, then paste ONLY the chatbot's reply (the lyrics with [verse]/[chorus] tags, or its JSON) and save.
```

It refuses the prompt itself ("You are a Tamil lyricist", a `RULES` line, `OUTPUT: only a JSON`) and terminal text (`PS F:\...>`, `python -m paattu`, a Python `Traceback`).

The "Next:" hints use the run's short id, so you can copy them as they are. The first line says why manual mode is used: `Manual lyrics mode (LYRICS_BACKEND=manual)` (your `.env`), `Manual lyrics mode (--lyrics-backend manual)`, `Manual lyrics mode (the LLM backends failed: ...)` with the reason, or `Manual lyrics mode (no LLM key found)` only when no key is set.

**Common problems:**

| you see | fix |
|---|---|
| `ERROR: invalid brief ...` | Fix the field named in the message. See [05_BRIEFS_PRESETS_LYRICS.md](05_BRIEFS_PRESETS_LYRICS.md). |
| `response.txt has no lyrics yet (only # comment lines). Did you save it (Ctrl+S)? Is it the response.txt of THIS run?` | Paste the reply **below** the `#` lines and **save** the file before pressing Enter. Check that the folder name has the run id shown in big digits. |
| `Not accepted: response.txt contains the prompt ...` / `... text copied from the PowerShell terminal` | Delete everything below the `#` lines, paste only the chatbot's reply, save, press Enter. |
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
python -m paattu generate 115951 --takes 2 --clarity               # 110 bpm preset -> 99 bpm
python -m paattu generate 115951 --takes 2 --bpm 100
python -m paattu generate 115951 --takes 2 --seed 1910755937     # same seeds as before
python -m paattu generate RUN --backend hf_space --takes 2
python -m paattu generate RUN --backend colab                 # only writes job.json
python -m paattu generate RUN --import takes.zip              # after Colab
```

**Example output (your real run 115951, inside `make --takes 2 --clarity`, worker warm, shortened):**

```
Clarity mode: 110 -> 99 bpm, caption adds 'clear diction, slow vocal delivery, vocals upfront'
Caption: tamil pop, birthday celebration, upbeat, acoustic guitar, tabla, claps, bright, joyful, catchy chorus, happy, clear female tamil vocals, tamil lyrics, clear diction, slow vocal delivery, vocals upfront
Model acestep-v15-turbo; 2 take(s), seeds 1910755937..1910755938, 60 s, 99 bpm
job 20261218-115951_birthday-divya: 2 takes, 60 s, 99 bpm, steps 8 (server)
model acestep-v15-turbo already loaded: no load time
take 1/2 (take_01, seed 1910755937, tamil) started: acestep-v15-turbo, 8 steps, 60 s
take 1/2 done in 292s, VRAM peak 3.7 GB -> take_01.wav
take 2/2 (take_02, seed 1910755938, tamil) started: acestep-v15-turbo, 8 steps, 60 s
take 2/2 done in 137s, VRAM peak 3.7 GB -> take_02.wav
2/2 takes generated in 7.2 min, VRAM peak 3.7 GB
  + takes\take_01.wav
  + takes\take_02.wav
```

`(server)` and `already loaded: no load time` mean the job went to the warm worker. The first take was slower (292 s) because the worker had been idle; the second took 137 s.

**Before v0.2** (run 123731, 16 Dec 2026, no worker), the same 2 takes took 24.0 minutes, because the model first loaded for 407 s and RAM was short:

```
loaded acestep-v15-turbo in 407s (dtype torch.bfloat16)
take 1/2 done in 629s, VRAM peak 3.5 GB -> take_01.wav
take 2/2 done in 383s, VRAM peak 3.7 GB -> take_02.wav
2/2 takes generated in 24.0 min, VRAM peak 3.7 GB
```

Start the worker once with `python -m paattu server start --wait` and later runs skip the load (see [`server`](#server)).

The output also has an **ETA** line before generating, made from your own past timings (`model_cache\timings.json`), for example `ETA ~ 17 min (load 7 + 2 x 5.0 min, from 4 past takes)`. With the worker warm it ends with `; model already loaded by the server`.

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
python -m paattu score 115951
```

**Example output (your real run 115951, 18 Dec 2026):**

```
                                          ranked takes
┌───┬─────────┬───────┬────────────┬────────┬────────┬─────────┬──────┬───────┬──────┬─────────┬─────┬──────┐
│ # │ take    │ score │ seed       │ script │ recall │ lenient │ name │ LUFS  │ TP   │ silence │ dur │ bar  │
├───┼─────────┼───────┼────────────┼────────┼────────┼─────────┼──────┼───────┼──────┼─────────┼─────┼──────┤
│ 1 │ take_01 │ 86.5  │ 1910755937 │ tamil  │ 62%    │ 62%     │ yes  │ -13.7 │ -0.9 │ 0.0s    │ 60s │ FAIL │
│ 2 │ take_02 │ 82.8  │ 1910755938 │ tamil  │ 49%    │ 51%     │ yes  │ -14.2 │ -0.3 │ 0.0s    │ 60s │ FAIL │
└───┴─────────┴───────┴────────────┴────────┴────────┴─────────┴──────┴───────┴──────┴─────────┴─────┴──────┘
Wrote scores.csv, report.md

Next: python -m paattu listen 115951  or  python -m paattu pick 115951 1
```

- `recall` is **strict** recall: the share of lyric words whisper heard exactly. The bar uses it.
- `lenient` forgives sound-alike letters. It is used for ranking only.
- A `you` column appears after `#` once you rated takes with `listen`.

Both say FAIL because strict recall is below 70 %, yet the song sounds good by ear. What that means and what to do is in [FAIL but sounds good](06_QUALITY_SCORING.md#fail-but-sounds-good). (Before v0.2, run 123731 had 59 % and 36 %.) On CPU, whisper takes about 1 to 3 minutes per minute of audio.

**An English song** (run 220007) shows `0%` recall and `no` for the name, with scores of 49.8 and 48.8. That says nothing about the singing: see [English songs always say FAIL](06_QUALITY_SCORING.md#english-songs-always-say-fail).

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
python -m paattu listen 115951
python -m paattu listen 115951 --take 2
```

**Example output** (the prompts are the real text from the program; the numbers are what you type):

```
Each take opens in your music player. Rate it 1 (bad) to 5 (great); Enter skips.
  clarity = can you understand the words?   overall = would you send this to the customer?
  The player may take the keyboard: click back in this terminal window before you type.

1/2: take_01  "F:\AI automation\paattu-studio\Main_content\runs\20261218-115951_birthday-divya\takes\take_01.wav"
  clarity 1-5: 4
  overall 1-5: 3
  saved: take_01 clarity 4, overall 3

2/2: take_02  "F:\AI automation\paattu-studio\Main_content\runs\20261218-115951_birthday-divya\takes\take_02.wav"
  clarity 1-5: 2
  overall 1-5:
  saved: take_02 clarity 2, overall -
...the ranked takes table again, now with a "you" column...

Next: python -m paattu pick 115951 1
```

No takes have been rated on this PC yet, so the docs show no real table with a `you` column. If you press Enter for every answer (or the music player took your typing), paattu says `No ratings saved. Did the music player take the keyboard?` and asks `Rate again?`.

At the `clarity 1-5:` and `overall 1-5:` prompts, type **only a number** from 1 to 5, or press Enter to skip. Anything else (for example a `python -m paattu ...` command pasted by mistake) is not run. paattu only says `type a number from 1 to 5, or press Enter to skip` and asks again. Press Enter to skip, or Ctrl+C to stop (ratings already given are kept). Then type your command at the normal `PS ...>` prompt.

---

## pick

**What it does:** masters the take you choose (trim, fades, -14 LUFS), writes `final.wav` and `final.mp3`, makes `preview.mp3` (20 s, starting at the **first chorus**, found from whisper's word times; 25 % into the song if the chorus is not found), copies the lyrics, renders the two lyric videos, and rewrites `report.md` with the final PASS/FAIL.

**When:** after `score`, once you have listened to the takes. Also when a run has no `final\` folder, because the pick step never ran.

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
python -m paattu pick 115951 1
python -m paattu pick 115951 1 --background assets\backgrounds\cake.jpg
python -m paattu pick 115951 2 --no-video
python -m paattu pick 115951 1 --stems --vocal-gain 2
```

**Example output (your real run 115951, take 1; it took 41 s):**

```
  + final.wav, final.mp3
  + preview.mp3 (starts at the first chorus, 31.4 s)
  + video_9x16.mp4
  + video_16x9.mp4

Final: -13.9 LUFS, -1.5 dBTP, 57.3 s -> FAIL
Report: "F:\AI automation\paattu-studio\Main_content\runs\20261218-115951_birthday-divya\report.md"
───────────────── Play these before you send anything ─────────────────
  full song:                      "F:\...\runs\20261218-115951_birthday-divya\final\final.mp3"
  preview (send before payment):  "F:\...\runs\20261218-115951_birthday-divya\final\preview.mp3"
  video:                          "F:\...\runs\20261218-115951_birthday-divya\final\video_9x16.mp4"
  No ratings yet: your ears decide, not the score. Rate with python -m paattu listen 115951
When it sounds right: python -m paattu deliver 115951
```

FAIL here is only the 62 % recall. Loudness, peak, name and silence all pass (see [report](#report)). The song is 57.3 s because mastering cut the silence at the start and end. Play the three files, then run `deliver`.

**Your English song (run 220007).** Whisper could not match any line, so `pick 220007 1` prints this. The song is finished all the same:

```
  + final.wav, final.mp3
  + preview.mp3 (starts 25% in; chorus not found)
note: no lyric line matched the transcript; lines are spread evenly
  + video_9x16.mp4
  + video_16x9.mp4

Final: -14.0 LUFS, -1.5 dBTP, 56.0 s -> FAIL
```

**Common problems:**

| you see | fix |
|---|---|
| `ERROR: ...\take_03.wav not found. Takes: ['take_01.wav', 'take_02.wav']` | Use a take number from the list. |
| `demucs not installed - skipping stems` | Install demucs (see [04_SETUP_AND_CONFIG.md](04_SETUP_AND_CONFIG.md)), or skip `--stems`. |
| `video skipped: could not download Noto Sans Tamil` | Needs internet once. Or put `NotoSansTamil-Regular.ttf` in `assets\fonts\` yourself. |
| `note: no lyric line matched the transcript; lines are spread evenly` | The video still works, but the timing is a guess. Check it before sending. |

---

## deliver

**What it does:** makes `RUN\deliver\` with exactly the files to send to the customer, and two ready messages in Tanglish. It copies `final.mp3`, `video_9x16.mp4`, `video_16x9.mp4`, the lyrics and `preview.mp3` from `final\`, and writes `preview_message.txt` and `whatsapp_message.txt`. The folder is made fresh each time, so run it again after you pick another take.

**When:** after `pick`, once you have played the song and you are happy with it.

| item | meaning |
|---|---|
| `RUN` (required) | Run folder (path, name or unique part, for example `115951`). |

```powershell
python -m paattu deliver 115951
explorer "runs\20261218-115951_birthday-divya\deliver"
```

**Example output (your real run 115951):**

```
┌──────────── THIS RUN ────────────┐
│  █    █   ███  ███  ███   █  │
│ ██   ██   █    █ █  █    ██  │
│  █    █   ███  ███  ███   █  │
│  █    █     █    █    █   █  │
│ ███  ███  ███  ███  ███  ███ │
└──────────────────────────────┘
Run folder: 20261218-115951_birthday-divya
Only use files from the folder whose name has 115951 in it.
  + final.mp3
  + video_9x16.mp4
  + video_16x9.mp4
  + lyrics.ta.txt
  + preview.mp3
  + whatsapp_message.txt
  + preview_message.txt

1. Before payment: send preview.mp3 with the text in preview_message.txt.
2. After payment: send final.mp3, the 2 videos and the lyrics with the text in whatsapp_message.txt.

Deliver folder: "F:\AI automation\paattu-studio\Main_content\runs\20261218-115951_birthday-divya\deliver"
```

**`preview_message.txt`** (real, for Divya):

```
Hi! Divya-kaaga paattu ready 🎶
Idhu 20 second preview (preview.mp3). Idhula watermark sound irukkum, full song-la irukkaadhu.

Pidichirundha payment pannunga. Payment vandhadhum anuppuven:
- full song (MP3)
- 2 lyric videos (Reels/Status size and YouTube size)
- lyrics

Edhavadhu maathanumna ippove sollunga.
```

**`whatsapp_message.txt`** (real, for Divya):

```
Hi! Divya-kaaga 30th birthday paattu ready 🎉

Indha files anuppirukken:
1. final.mp3 - full song (MP3)
2. video_9x16.mp4 - lyric video for Reels / Status / Shorts
3. video_16x9.mp4 - lyric video for YouTube / TV
4. lyrics.ta.txt - lyrics in Tamil

Licence: for personal use and your own channel / social media.
Resell panna koodaadhu, vera yaarukkum vikka koodaadhu.

Kettu paathutu eppadi irukkunu sollunga. Romba thanks! 🙏
```

Edit the messages in PyCharm before sending if you like (add your price, UPI id or name). paattu never adds prices or payment details. The messages are always in Tanglish, also for an English song: write your own for a customer who doesn't speak Tamil.

**Common problems:**

| you see | fix |
|---|---|
| `ERROR: no ...\final\final.mp3: pick a take first` | Run `python -m paattu pick RUN N` first. |
| `missing: video_16x9.mp4 (re-run pick to make it)` | The videos were skipped when you picked (video turned off, or a video error). Run `pick` again with videos on, then `deliver`. |
| `missing: lyrics.ta.txt (re-run pick to make it)` | Normal for a song with no Tamil lyrics, such as an English one. Ignore it: `lyrics.tanglish.txt` is in the folder. |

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
| `--open` / `--no-open` | Manual lyrics: open **this run's** `prompt.txt` and `response.txt` in the default editor (default: open). |

`make` has no `--model`, `--steps` or `--vocal-gain`. For those, use the single-stage commands.

**Examples:**

```powershell
python -m paattu make briefs\birthday-divya.yaml --takes 2 --clarity      # your real order, run 115951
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
Listen to the top takes and rate them now? (rated takes rank first) [Y/n]:
──────────── Top 3 ────────────
...table...
Pick take number [1]:
  + final.wav, final.mp3
  + preview.mp3 (starts at the first chorus, 31.4 s)
  + video_9x16.mp4
  + video_16x9.mp4
Final: -13.9 LUFS, -1.5 dBTP, 57.3 s -> FAIL
...Play these before you send anything: full song, preview, video (full paths)...
When it sounds right: python -m paattu deliver 115951
Done. Outputs in F:\...\runs\20261218-115951_birthday-divya\final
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
python -m paattu resume RUN                         # a scored run: goes straight to rating and pick
python -m paattu resume RUN --yes                   # auto-pick the best take
python -m paattu resume RUN --override-qa           # QA errors, continue anyway
python -m paattu resume RUN --backend colab         # write job.json for Colab, then stop
python -m paattu resume RUN --import takes.zip      # after Colab; also looks in Downloads
```

**Example output** (run 123731, from before v0.2, which was scored but never picked):

```
Run F:\AI automation\paattu-studio\Main_content\runs\20261216-123731_birthday-priya; done: lyrics, approved, generate, score
Scores already in scores.json
Listen to the top takes and rate them now? (rated takes rank first) [Y/n]:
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
python -m paattu report 115951
python -m paattu report 123451     # a run that stopped before lyrics were pasted
```

**Example output (your real run 115951, after `pick`):**

```
# Run report: 20261218-115951_birthday-divya

- Generated: 2026-12-18 12:42
- Preset: **birthday** | length: short (60 s) | vocal: female | bpm: 99 (clarity, from 110)
- For: **Divya** (30th birthday, sister)
- Backend: local | model: acestep-v15-turbo | base seed: 1910755937

## Generation

- GPU: NVIDIA GeForce GTX 1650 (4.3 GB) | VRAM peak 3.7 GB | total 7.2 min
- take_01: acestep-v15-turbo, 8 steps, 60 s, 292 s to generate, VRAM peak 3.7 GB
- take_02: acestep-v15-turbo, 8 steps, 60 s, 137 s to generate, VRAM peak 3.7 GB

## Takes (ranked)

| take | you | total | seed | script | recall strict | recall lenient | name | LUFS | ... | bar (pre-master) |
|---|---|---|---|---|---|---|---|---|---|---|
| take_01 | - | 86.5 | 1910755937 | tamil | 62% | 62% | yes | -13.7 | ... | FAIL |
| take_02 | - | 82.8 | 1910755938 | tamil | 49% | 51% | yes | -14.2 | ... | FAIL |

## Final master (take_01)

| check | value | result |
|---|---|---|
| lyric words recognised >= 70% | 62% | FAIL |
| recipient name heard | yes | PASS |
| no clipping (true peak <= -1.0 dBTP) | -1.50 dBTP | PASS |
| loudness -14 +-1 LUFS | -13.94 LUFS | PASS |
| no silence > 2 s inside | 0.00 s | PASS |

## Overall: **FAIL**
```

(Columns `TP dBTP`, `max silence s` and `dur s` and the note under the table are cut here. The full report is in [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md#reading-reportmd).) The `bpm` line shows the tempo the takes were made at. Before v0.2.1 it showed the preset's 110 even with `--clarity`.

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

**Example output (your PC, 20 Dec 2026):**

```
                                     recent runs
┌─────────────────────────────────────────────────────┬─────────┬───────────────────┐
│ run                                                 │ stage   │ result            │
├─────────────────────────────────────────────────────┼─────────┼───────────────────┤
│ 20261219-220007_melody-dilshani                     │ pick    │ FAIL              │
│ 20261218-115951_birthday-divya                      │ pick    │ FAIL              │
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

<div class="keep">

## Running the tests

This is not a paattu command, but you will use it:

```powershell
python -m pytest
```

Expected: `{{TEST_COUNT}}` (the count when this guide was built), or more after new tests. No GPU and no internet needed. See [07_CODE_GUIDE.md](07_CODE_GUIDE.md).

To run only one test file, name it: `python -m pytest tests\test_ratings_make.py`. A failing test prints its name, the file and line, and what it expected. Copy that text when you ask for help; it says exactly what broke.

</div>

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

### deliver

<!-- help:deliver -->
```text
Usage: python -m paattu deliver [OPTIONS] {run}

 Make RUN/deliver/ with final.mp3, the 2 videos, lyrics, preview.mp3 and ready WhatsApp messages.

┌─ Arguments ─────────────────────────────────────────────────────────────────────────────────────┐
│ *    run      <str>  Run folder (path, name, or unique part, e.g. 115951) [required]            │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────────────────────────────────────────────┐
│ --help        <bool>  Show this message and exit.                                               │
└─────────────────────────────────────────────────────────────────────────────────────────────────┘
```
<!-- /help:deliver -->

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
│ --open               --no-open    <bool>  Open this run's response.txt (manual lyrics) and the  │
│                                           lyrics files in the default editor                    │
│                                           [default: open]                                       │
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
│ --open                 --no-open     <bool>                    Manual lyrics: open THIS run's   │
│                                                                prompt.txt and response.txt in   │
│                                                                the default editor               │
│                                                                [default: open]                  │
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
│ --open                 --no-open     <bool>                    Manual lyrics: open THIS run's   │
│                                                                prompt.txt and response.txt in   │
│                                                                the default editor               │
│                                                                [default: open]                  │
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
