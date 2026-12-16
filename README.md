# paattu-studio

A Python pipeline that turns a short **brief** into a finished, sellable **Tamil song or instrumental**, using only free tools whose licences allow commercial use.

```
brief.yaml ─► lyrics (LLM) ─► lyrics QA ─► ACE-Step 1.5 (N takes) ─► whisper + loudness scoring
          ─► pick best ─► master (-14 LUFS) ─► final.wav / final.mp3 ─► watermarked preview ─► lyric videos
```

Order management is out of scope.

---

## Licensing rules (read first)

- **Only use generators whose licence allows selling the outputs.**
  - ACE-Step 1.5: **MIT** (code and weights). Outputs can be used commercially. This is the only music model used here.
  - **Do NOT** use Suno free-tier outputs (non-commercial) or Meta MusicGen weights (CC-BY-NC).
- **No film tunes. No imitation of real singers' voices.** Don't name real singers, composers or films in briefs or style tags. Add known film hooks to `data/banned_phrases.txt` so lyrics QA rejects them.
- Lyrics LLMs (Gemini, Groq, Ollama models) are only used for text you then edit. Check each provider's terms for your use.
- Noto Sans Tamil (used in videos) is licensed under the SIL Open Font License.
- Whisper (faster-whisper) and demucs are MIT. They're used for analysis and stems only.

---

## Setup (Windows 11, PowerShell)

Requires **Python 3.11** (3.12 also works; 3.13/3.14 lack some ML wheels) and **ffmpeg** on PATH.

```powershell
# ffmpeg (if missing):  winget install Gyan.FFmpeg   (then open a new terminal)
ffmpeg -version

cd paattu-studio
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt          # CPU-only, about 300 MB
copy .env.example .env                   # then fill in any keys you have
python -m paattu doctor
```

In PyCharm, set the interpreter to `.venv\Scripts\python.exe`, then run `python -m paattu ...` in the terminal.

### API keys (`.env`, all optional and all free)

| key | used for | get it |
|---|---|---|
| `GEMINI_API_KEY` | lyrics (Gemini free tier) | https://aistudio.google.com/apikey |
| `GROQ_API_KEY` | lyrics (Groq free tier) | https://console.groq.com/keys |
| `OLLAMA_HOST` / `OLLAMA_MODEL` | lyrics with a local LLM | https://ollama.com |
| `HF_TOKEN` | **strongly recommended**: more ZeroGPU quota on the ACE-Step Space | https://huggingface.co/settings/tokens (read token) |

With no lyrics key, `lyrics` falls back to **manual mode**. It writes `prompt.txt`; you paste it into any free chatbot and save the reply to `response.txt`.

### Local GPU setup (default music backend)

Music is generated on this PC by ACE-Step 1.5, which lives in its **own venv next to the project**. paattu's `.venv` stays small and free of version clashes (gradio, numpy, typer). paattu runs `notebooks/colab_generate.py` with that venv as a subprocess, the same script the Colab notebook uses. Everything goes on the project drive, nothing on C:.

```
F:\AI automation\paattu-studio\
  Main_content\          this repo (.venv = paattu only)
  ACE-Step-1.5\          official ACE-Step checkout
  acestep-venv\          Python 3.11 + torch 2.7.1+cu128 + ACE-Step (about 6 GB)
  model_cache\           checkpoints\ (2B turbo + VAE + text encoder + LM, 10.1 GB), hf\, tmp\, uv-cache\
  tools\uv\             standalone uv.exe
```

Install (PowerShell, from `F:\AI automation\paattu-studio`; total download about 14.6 GB):

```powershell
$B = "F:\AI automation\paattu-studio"
$env:UV_CACHE_DIR = "$B\model_cache\uv-cache"; $env:TMP = "$B\model_cache\tmp"; $env:TEMP = $env:TMP
# uv without installing anything on C:
Invoke-WebRequest https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip -OutFile uv.zip
Expand-Archive uv.zip "$B\tools\uv"; Remove-Item uv.zip
git clone --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git "$B\ACE-Step-1.5"
& "$B\tools\uv\uv.exe" venv --python 3.11 "$B\acestep-venv"
cd "$B\ACE-Step-1.5"
# uv honours ACE-Step's pyproject sources: torch 2.7.1+cu128 on Windows (needs driver CUDA >= 12.8)
& "$B\tools\uv\uv.exe" pip install --python "$B\acestep-venv\Scripts\python.exe" -e .
```

`.env`. These are also the defaults when the folders sit next to the project:

```
MUSIC_BACKEND=local
ACESTEP_VENV=F:\AI automation\paattu-studio\acestep-venv
ACESTEP_ROOT=F:\AI automation\paattu-studio\ACE-Step-1.5
PAATTU_MODEL_CACHE=F:\AI automation\paattu-studio\model_cache
HF_HOME=F:\AI automation\paattu-studio\model_cache\hf
```

Check it, then make a 30 s test take (the first run downloads the 10.1 GB of weights):

```powershell
python -m paattu doctor          # torch CUDA OK, GPU, VRAM, ACE-Step import, model cached, cache path
python -m paattu local-test      # one 30 s instrumental take: time + VRAM peak
```

**4 GB VRAM (GTX 1650)**: the default model is the 2B `acestep-v15-turbo`, with ACE-Step's tier-1 recipe: CPU offload of the text encoder, VAE and DiT, int8 weight-only quantisation, batch 1, no LM, and `empty_cache()` between takes.

- **dtype:** ACE-Step uses fp16 on pre-Ampere GPUs, but on the GTX 1650 that overflowed and produced NaN latents (silent output). The generator therefore uses **bfloat16** on GPUs older than Ampere (`--dtype auto`; override with `PAATTU_DTYPE=float32|float16|bfloat16`). bf16 is emulated on Turing, so it's slower, but it needs the same memory as fp16. float32 needs about twice the CPU RAM with offload (too much for 16 GB with other apps open), so it's only an automatic fallback if a take still comes out NaN.
- **Measured on this PC** (GTX 1650 4 GB, 16 GB RAM, 2026-12-16): a 30 s instrumental at 8 steps took **534 s to generate** (977 s wall clock including about 6 min of model loading), with a **VRAM peak of 3.47 GB**. The first run also downloads the 10.1 GB of weights (about 45 min at 5 MB/s). If a take runs out of GPU memory it retries automatically. Each step is used once, in this order: fewer inference steps (8 → 4), then a shorter duration (×0.75), then more CPU offload (VAE decode on CPU, ACE-Step save-memory mode), then a smaller model. A take that still fails is skipped and the run carries on. Every fallback is listed under **Generation** in `report.md`, and the full subprocess log is in `RUN\local_generate.log`. Close browsers, Discord and the NVIDIA overlay first: they use 1 to 1.5 GB of the 4 GB, and several GB of RAM that the CPU offload needs.

Optional: `requirements-gpu.txt` adds demucs for `--stems`. Install it into paattu's `.venv` only if you want stems.

---

## Commands

All commands are `python -m paattu <command>`. A `RUN` argument can be the full path, the folder name, or any unique part of it (for example `priya`).

| command | what it does |
|---|---|
| `doctor` | checks Python, ffmpeg, GPU/VRAM, torch, whisper settings, keys and which backends are available |
| `presets` | lists the presets (style tags, bpm, structure, default length) |
| `new-brief` | asks questions and writes `briefs/<slug>.yaml` |
| `lyrics BRIEF` | makes a run folder, generates Tamil + Tanglish lyrics, runs QA and opens them for editing |
| `generate RUN [--takes 4] [--backend auto\|hf_space\|local\|colab] [--seed N] [--override-qa]` | re-checks lyrics QA (on errors it asks yes-anyway / re-check / quit), then generates N takes with seeds N..N+3 into `takes/take_XX.wav` and writes `job.json` |
| `score RUN` | whisper + loudness scoring; writes `scores.csv` and `report.md` and prints a ranked table |
| `pick RUN TAKE [--no-video] [--stems] [--vocal-gain -2] [--background img.jpg]` | masters the take, then makes the preview and videos in `final/` and marks the report PASS/FAIL |
| `make BRIEF [--yes] [--override-qa] [--no-preview-text]` | everything: lyrics → **pause for your approval** → generate → score → top 3 → pick → outputs. If it stops, it prints the `resume` command |
| `resume RUN [same options as make] [--import takes.zip]` | continues RUN from its last completed stage (lyrics → approve → generate → score → pick) using the files already in the folder |
| `report [RUN]` | prints `report.md` of RUN, or of the latest run (shows QA status and the next stage if there is no report yet) |
| `runs [--limit 15]` | lists recent runs with their last stage and PASS/FAIL |
| `local-test [--duration 30]` | generates one instrumental test take on this PC and prints the time and VRAM peak |
| `space-info [--space ID]` | prints the Hugging Face Space API so you can update `data/acestep_space_map.yaml` |

### Examples

```powershell
python -m paattu presets
python -m paattu new-brief

# step by step
python -m paattu lyrics briefs\example_birthday.yaml
#   ...edit runs\<run>\lyrics.ta.txt / lyrics.tanglish.txt if needed...
python -m paattu generate priya --takes 4
python -m paattu score priya
python -m paattu pick priya 3 --background assets\backgrounds\cake.jpg

# one shot
python -m paattu make briefs\example_love.yaml

# it stopped (quit, QA, Space quota, crash)? carry on where it left off
python -m paattu resume priya
python -m paattu report priya       # or just: python -m paattu report   (latest run)
python -m paattu runs

# instrumental (no lyrics, no whisper)
python -m paattu make briefs\example_instrumental.yaml --no-video

# no GPU and Space quota used up: Colab route (see "Colab (free T4)" below)
python -m paattu resume priya --backend colab          # writes runs\<run>\job.json
python -m paattu resume priya --import takes.zip       # after Colab; finds it in Downloads too
```

### Brief format

```yaml
recipient_name: Priya
tamil_name: "பிரியா"      # optional: the name in Tamil script, checked in lyrics.ta.txt
pronunciation: "PREE-yaa"
occasion: 25th birthday
relationship: best friend
memories: ["college canteen chai", "Kodaikanal rain trip", "exam notes for everyone"]  # exactly 3
mood: happy
preset: birthday          # see `presets`
language: both            # tamil | tanglish | both
length: short             # intro (15 s) | short (60 s) | full (about 3 min); default from preset
vocal: female             # male | female | none (forced to none for instrumental presets)
bpm: 104                  # optional override
```

Lyrics QA looks for `tamil_name` in the Tamil chorus and `recipient_name` in the Tanglish chorus (punctuation such as `பிரியா...` is ignored). Without `tamil_name` the name is transliterated automatically. If that spelling is not found either, you get a warning, not an error.

`language` decides what the music model sings. `tamil` sends Tamil script and `tanglish` sends romanised lyrics. `both` alternates scripts between takes, so the scorer can pick whichever ACE-Step pronounces better. You always get both scripts as files.

### Manual lyrics (no API key)

With no LLM key, `lyrics`/`make` writes `prompt.txt` and a `response.txt` that starts with a commented example (lines starting with `#` are ignored). Paste the chatbot reply below the comments in **any** of these formats:

1. JSON: `{"tamil": "[verse]\n...", "tanglish": "[verse]\n..."}`
2. Plain text: Tamil script first, then a line `=== TANGLISH ===`, then the Tanglish:
   ```
   [verse]
   காலை சூரியன் உனக்காக உதிச்சு
   [chorus]
   ஹேப்பி பர்த்டே பிரியா, பிரியா
   === TANGLISH ===
   [verse]
   Kaalai sooriyan unakkaaga udhichchu
   [chorus]
   Happy birthday Priya, Priya
   ```
3. Only Tamil script, or only Tanglish. The script is detected automatically and the song is generated from what exists. QA warns about the missing one.

You can also skip `response.txt` and write `lyrics.ta.txt` / `lyrics.tanglish.txt` in the run folder directly. At the approval prompt, press `r` to re-check after any edit. If QA has errors the prompt offers `[y]es-anyway / [r]e-check after editing / [q]uit`. `y` continues and `report.md` records "QA overridden by user".

### Resume

Every stage is recorded in `run.json` (lyrics → approved → generate → score → pick). `python -m paattu resume RUN` skips what is done and continues with the files in the folder: it parses `response.txt` if the lyrics files are missing, re-checks QA, generates, scores and picks. Runs created before `run.json` existed are handled too, because stages are inferred from the files. Use `--yes` for no prompts. With `--yes`, QA errors stop the run unless you also pass `--override-qa`.

### Run folder

```
runs/20261216-114311_birthday-priya/
  run.json              # completed stages, qa_override, picked take
  brief.yaml  prompt.txt  response.txt  lyrics.ta.txt  lyrics.tanglish.txt  lyrics.json  qa.json
  job.json              # every generation parameter + seed per take: reproducible
  takes/take_01.wav ... transcripts/take_01.json
  scores.csv  scores.json  lyric_timing.json  report.md
  final/final.wav (48 kHz/24-bit)  final.mp3 (320k)  preview.mp3 (20 s, 96k, watermarked)
        video_9x16.mp4  video_16x9.mp4  [instrumental.wav with --stems]  lyrics.*.txt
```

---

## Backend choice guide

| your situation | use |
|---|---|
| 4 GB NVIDIA (**this machine: GTX 1650**) | `local` (default): 2B turbo, everything offloaded + int8, OOM fallbacks |
| 6–8 GB NVIDIA | `local`: same low-VRAM recipe, more headroom |
| No usable GPU | `--backend colab` (free T4) or `--backend hf_space` |
| 12 GB+ NVIDIA | `local`, fastest and unlimited |
| Want the best quality | `hf_space` (it serves `acestep-v15-xl-turbo`), or `--model acestep-v15-xl-turbo` locally on 16 GB+ |

- `auto` means `MUSIC_BACKEND` from `.env`, **default `local`**. `hf_space` and `colab` are only used when you pass `--backend hf_space` or `--backend colab`.
- **hf_space**: the official Space `ACE-Step/Ace-Step-v1.5` runs on ZeroGPU. Each call reserves about 180 s of GPU time. **Anonymous users run out after about one call per day.** A free HF account token gives much more quota, and HF PRO more again. Argument names are mapped in `data/acestep_space_map.yaml`, last verified 2026-12-16. If the Space changes, run `space-info` and update the map.
- **local**: the separate ACE-Step venv (see "Local GPU setup"). Under 7 GB VRAM it uses ACE-Step's low-VRAM tier automatically, with the OOM fallbacks described there.
- **colab**: free T4 (16 GB). `notebooks/acestep_colab.ipynb` reads your `job.json`, so the seeds, lyrics and caption are identical to what a local run would use. See the next section.

### Colab (free T4), step by step

1. On your PC: `python -m paattu resume RUN --backend colab`. This writes `runs\RUN\job.json` (lyrics, caption, seeds, model).
2. Open https://colab.research.google.com, choose **File → Upload notebook**, and pick `notebooks\acestep_colab.ipynb`.
3. **Runtime → Change runtime type → T4 GPU → Save**.
4. Optional: to keep the model weights between sessions, set `USE_DRIVE = True` in cell 2 (it asks for Drive access). The weights then go to `MyDrive/paattu_cache`.
5. **Runtime → Run all**. The cells:
   1. Check: prints the GPU, and stops if there is none.
   2. Cache: `/content/hf_cache`, or Drive.
   3. Setup: `uv` and a **Python 3.11 venv** in `/content/acevenv` (Colab's own Python 3.13 is too new for ACE-Step). It clones ACE-Step 1.5 and installs the torch build that matches the driver's CUDA version (cu128 from driver 12.8 up, otherwise cu126). It ends with `ACE-Step OK`. Re-running skips the steps that are already done. If uv fails, it falls back to `pip install -e . --ignore-requires-python` in the kernel.
   4. Upload: a **Choose files** button appears. Pick `runs\RUN\job.json`.
   5. Script: downloads `notebooks/colab_generate.py` from GitHub, or uses the copy embedded in the notebook.
   6. Generate: prints the download sizes first (about 10 to 20 GB on the first run), then `take 1/4 done in 70s` style progress. The model is `acestep-v15-xl-turbo` with CPU offload and int8 on the T4. If it won't load or runs out of memory, the script falls back to the 2B `acestep-v15-turbo`. A take that still fails after a retry is skipped and logged in `meta.json`.
   7. Download: saves `takes.zip` to your Downloads folder.
   8. Optional: players for listening to the takes in Colab.
6. On your PC: `python -m paattu resume RUN --import takes.zip`. This looks in the current folder, then in Downloads (including renamed copies like `takes (1).zip`). It checks that `meta.json` matches the run's `job.json` and refuses a zip made for another run or from an older job.json. Then it unpacks into `RUN\takes` and continues with score → pick → master → preview → video.

Free Colab limits: about 12 h per session at most, a disconnect after about 90 min idle, and a daily GPU quota that varies ("cannot connect to GPU backend": try later or with another Google account). `/content` is wiped when the session ends, so download `takes.zip` straight away. Rebuild the notebook after editing the script with `python scripts/build_colab_notebook.py` (a test checks they match).

Whisper runs on the CPU with the `small` model (int8), taking about 1–2 minutes per minute of audio. It switches to `medium` on CUDA with at least 6 GB of VRAM. You can override this with `WHISPER_MODEL` and `WHISPER_DEVICE`.

---

## Quality bar

These rules are enforced in `score` and `pick`, and recorded in `report.md` as **PASS/FAIL**:

| check | rule |
|---|---|
| intelligibility | **≥ 70 %** of lyric words recognised by whisper (fuzzy match on normalised Tamil) |
| name | recipient name heard (Latin or Tamil spelling) |
| clipping | no clipped samples, true peak **≤ -1.0 dBTP** |
| gaps | **no silence > 2 s** inside the song (leading and trailing silence is trimmed) |
| loudness | **-14 LUFS ± 1** (final master; post targets -14 LUFS / -1.5 dBTP) |

Instrumentals skip the speech checks. Raw takes are judged without the loudness and peak checks ("pre-master"), because mastering fixes those.

**Take ranking** (0–100): recall 35 %, name 15 %, inner silence 20 %, clipping 15 %, duration vs target 10 %, raw loudness 5 %. Speech terms are dropped and the rest renormalised for instrumentals.

**Lyrics QA** blocks generation on these hard errors: an invalid or missing section tag, fewer than 2 name mentions in any `[chorus]`, a banned phrase, or more than 15 % English words in the Tamil-script lyrics. Uneven syllable counts per section and Tamil/Tanglish mismatches show up as warnings.

---

## Tests

```powershell
python -m pytest
```

The suite covers brief validation, presets, lyrics prompt/parsing (with mocked backends), lyrics QA, scoring maths, ffmpeg post-processing and preview on generated sine-wave audio, Space argument mapping, takes import, subtitle timing and ASS output, the quality bar, and the CLI. It needs no GPU and no network.

## Troubleshooting

- `You have exceeded your ZeroGPU quota`, or `Model not fully initialized` from the Space: set `HF_TOKEN` in `.env`, wait for the reset, or use `--backend colab`.
- Local: `Generation produced NaN or Inf latents ... float16`: this is fp16 overflow on a pre-Ampere GPU. Keep `--dtype auto` (bf16) or set `PAATTU_DTYPE=float32` if you have the RAM. (ACE-Step's own hint mentions `ACESTEP_DTYPE`, but nothing in ACE-Step reads that variable.)
- Local is very slow, or the PC freezes during model load: it is swapping. Close RAM-heavy apps, because the CPU offload keeps the model weights in RAM (several GB).
- Colab `requires a different Python: 3.13`: you have an old notebook. Re-upload `notebooks\acestep_colab.ipynb` (the current one installs into a Python 3.11 venv).
- `Model not fully initialized`: the Space only loads `acestep-v15-xl-turbo`, so keep that as the hf_space model (the default).
- Whisper recall is low even though the vocals sound clear: install demucs (`requirements-gpu.txt`) and listen to `--stems` output. Dense mixes hurt recognition, and the Tamil vs Tanglish script choice matters too, so compare the two takes in a `both` run.
- Tamil prints as boxes or `????` in PowerShell: run `chcp 65001` first and pick a terminal font with Tamil glyphs (for example **Nirmala UI**; Windows Terminal → Settings → Profile → Appearance). paattu already switches its own output to UTF-8. Add `--no-preview-text` to print only the lyric file paths.
- Video text shows boxes: delete `assets/fonts/*.ttf` so the font downloads again.

## Roadmap

- **v0.2**: Gradio UI: brief form, lyrics editor with live QA, take player with scores, one-click pick and download.
- **v0.3**: LoRA fine-tune of ACE-Step 1.5 on licensed or self-recorded Tamil styles (kuthu, gaana, folk, devotional) for better Tamil pronunciation, plus a Tamil G2P pass for lyrics.
- Later: chorus detection for previews, multi-voice duets, batch briefs from CSV.
