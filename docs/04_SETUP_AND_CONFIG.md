# Setup and configuration

This page installs everything from zero on Windows 10 or 11 with PowerShell, explains every `.env` setting, and compares the four ways to get music.

## Why there are two Python environments

A **venv** ("virtual environment") is a private folder of Python packages for one project, so projects don't break each other.

paattu uses **two** venvs:

| venv | where | what is in it | size |
|---|---|---|---|
| `.venv` | `Main_content\.venv` | paattu's small packages: typer, rich, pydantic, faster-whisper, pyloudnorm... | about 650 MB |
| `acestep-venv` | `F:\AI automation\paattu-studio\acestep-venv` | ACE-Step 1.5, torch 2.7.1 with CUDA 12.8, gradio... | about 6 GB |

**Why separate?** ACE-Step needs exact versions of torch, numpy, gradio and typer that clash with paattu's. Keeping them apart means a pip install in one can never break the other. paattu talks to ACE-Step by starting a separate process (see [07_CODE_GUIDE.md](07_CODE_GUIDE.md)).

**Everything is on F:.** Model weights, caches and temp files all go under `F:\AI automation\paattu-studio\model_cache`. C: stays clean.

---

## Install from zero

### Step 1: Python 3.11

paattu needs Python **3.11** (3.12 also works). 3.13 and newer are missing some machine-learning packages.

1. Download the Python 3.11 Windows installer (64-bit) from https://www.python.org/downloads/windows/.
2. In the installer, tick **"Add python.exe to PATH"**, then click Install.
3. Check it in a new PowerShell window:

   ```powershell
   py -3.11 --version
   ```

   Expected: `Python 3.11.9` (or another 3.11.x).

### Step 2: ffmpeg

**ffmpeg** is a free command-line tool that reads, converts and measures audio and video. paattu uses it for loudness, mastering, previews and videos.

```powershell
winget install Gyan.FFmpeg
```

Close PowerShell and open a new window (so PATH is reloaded), then:

```powershell
ffmpeg -version
```

Expected first line: `ffmpeg version 9.1-full_build-www.gyan.dev ...` (or similar). `ffprobe` comes with it.

### Step 3: Git (if missing)

```powershell
winget install Git.Git
```

### Step 4: get the code and make the main `.venv`

```powershell
cd "F:\AI automation\paattu-studio"
git clone https://github.com/sanjay200k/paattu-studio.git Main_content
cd Main_content
git checkout main
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

If `Activate.ps1` is blocked ("running scripts is disabled on this system"), run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

**PyCharm:** File → Settings → Project → Python Interpreter → Add Interpreter → Existing → `F:\AI automation\paattu-studio\Main_content\.venv\Scripts\python.exe`. Then use PyCharm's Terminal tab for `python -m paattu ...` commands.

### Step 5: the separate ACE-Step venv on F:

This step downloads about 4.5 GB of packages. The model weights (10.1 GB) come later, on the first generation.

**uv** is a fast Python installer. We use a standalone `uv.exe` so nothing is installed on C:.

Run these lines in PowerShell, one by one:

```powershell
$B = "F:\AI automation\paattu-studio"

# keep uv's cache and all temp files on F:
$env:UV_CACHE_DIR = "$B\model_cache\uv-cache"
$env:TMP = "$B\model_cache\tmp"; $env:TEMP = $env:TMP
New-Item -ItemType Directory -Force "$B\model_cache\tmp", "$B\tools\uv" | Out-Null

# 1. get uv.exe
Invoke-WebRequest https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip -OutFile "$B\uv.zip"
Expand-Archive "$B\uv.zip" "$B\tools\uv"; Remove-Item "$B\uv.zip"

# 2. get ACE-Step 1.5
git clone --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git "$B\ACE-Step-1.5"

# 3. make a Python 3.11 venv for it
& "$B\tools\uv\uv.exe" venv --python 3.11 "$B\acestep-venv"

# 4. install ACE-Step and its CUDA torch into that venv
cd "$B\ACE-Step-1.5"
& "$B\tools\uv\uv.exe" pip install --python "$B\acestep-venv\Scripts\python.exe" -e .
cd "$B\Main_content"
```

ACE-Step's own settings make uv pick **torch 2.7.1+cu128** on Windows. That build needs an NVIDIA driver that supports **CUDA 12.8 or newer**. Check with `nvidia-smi` (top right: "CUDA Version: 12.8" or higher). If it is lower, update the NVIDIA driver.

**Checked on your PC (2026-12-17):** torch **2.7.1+cu128**, built for CUDA **12.8**. The venv was made by uv, so it has **no pip**: `acestep-venv\Scripts\python -m pip show torch` fails with "No module named pip". Check the version like this instead:

```powershell
& "F:\AI automation\paattu-studio\acestep-venv\Scripts\python.exe" -c "import torch; print(torch.__version__, torch.version.cuda)"
# 2.7.1+cu128 12.8
& "$B\tools\uv\uv.exe" pip show --python "$B\acestep-venv\Scripts\python.exe" torch
```

(The Colab notebook installs torch **2.10.0** into its own venv on Google's machine. That doesn't affect your PC.)

**Important:** never run `git clone` for ACE-Step **inside** `Main_content`. See "git embedded repo" in [08_TROUBLESHOOTING.md](08_TROUBLESHOOTING.md).

### Step 6: fill in `.env`

Open `Main_content\.env` in Notepad or PyCharm. The minimum for your PC:

```
MUSIC_BACKEND=local
ACESTEP_VENV=F:\AI automation\paattu-studio\acestep-venv
ACESTEP_ROOT=F:\AI automation\paattu-studio\ACE-Step-1.5
PAATTU_MODEL_CACHE=F:\AI automation\paattu-studio\model_cache
HF_HOME=F:\AI automation\paattu-studio\model_cache\hf
```

These are also the **defaults** when the folders sit next to `Main_content`, so even without these lines it works. Add API keys if you have them (see below).

### Step 7: check, then a test take

```powershell
python -m paattu doctor
python -m paattu local-test
```

The first `local-test` downloads the 10.1 GB of weights into `model_cache\checkpoints` (about 45 minutes at 5 MB/s). Then it makes a 30-second take.

Measured on your PC (instrumental, 8 steps, other apps closed):

| test | model load | generating the take | wall clock | VRAM peak |
|---|---|---|---|---|
| very first `local-test` (16 Dec 2026, right after the download) | ~6 min | 534 s | 977 s | 3.47 GB |
| `local-test --duration 30` (17 Dec 2026) | 393 s | **135 s** | 556 s | 3.47 GB |
| `local-test --duration 60` (17 Dec 2026, straight after) | 333 s | **132 s** | 502 s | 3.50 GB |
| your real song run 123731 (16 Dec, 2 × 60 s with vocals, browser open) | 407 s | 629 s, 383 s | 24 min | 3.7 GB |
| run 115951 (18 Dec, 2 × 60 s, warm worker) | none | 292 s, 137 s | 7.2 min | 3.7 GB |
| run 220007 (19 Dec, 2 × 60 s, warm worker) | none | 72 s, 448 s | 8.7 min | 3.7 GB |

**Why the first run was so much slower:** three one-time or avoidable costs, not the GPU itself.

1. **Cold disk cache.** The first time, all 10 GB of weights are read from the disk. The next load can take part of them from Windows' file cache in RAM. That is also why the 60 s test loaded 60 s faster than the 30 s test just before it.
2. **RAM pressure.** The generator needs about **10.3 GB of RAM** (working set) and commits about **18 GB** (more than the 15.9 GB your PC has, so the rest goes to the page file). During both tests the PC's RAM was **15.8 of 15.9 GB** full. With a browser or other apps open, Windows pages the offloaded model to disk while generating, and each take gets 3 to 5 times slower (629 s and 383 s in the real run vs 132 s today). Close other apps before generating.
3. **Warm-up.** The first take after a load pays for CUDA kernel setup and memory allocation. In the real run, take 1 needed about 9 minutes of diffusion and take 2 about 5.

Song length matters little on this PC (30 s and 60 s took the same time): moving the offloaded weights between RAM and the GPU costs more than the music itself. The fix for the load time is the persistent worker: `python -m paattu server start` loads the model once and keeps it (see [03_COMMANDS.md](03_COMMANDS.md#server)). Measured through the warm worker: a 60 s take in **63 s**, 65 s wall clock, with no model load.

### Step 8 (optional): demucs for `--stems`

**demucs** separates a song into vocals and music. It is only needed for `pick --stems`. It goes into paattu's `.venv` and pulls in torch (a big download, over 2 GB):

```powershell
pip install -r requirements-gpu.txt
```

ACE-Step does **not** belong in `.venv`. It lives in its own venv (step 5).

### Step 9: run the tests

```powershell
python -m pytest
```

Expected: `{{TEST_COUNT}}` (the count when this guide was built), or more after new tests. Any `failed` line means something is wrong.

---

## Every `.env` setting

`.env` is a plain text file of `NAME=value` lines in `Main_content`. paattu reads it on every start (with the `python-dotenv` package). It is in `.gitignore`, so your keys never go to GitHub. Lines that start with `#` are comments.

**Never paste your `.env` into a chat, an issue or a screenshot.** It holds secrets.

### Lyrics

| setting | default | what it changes | when to change it |
|---|---|---|---|
| `LYRICS_BACKEND` | `auto` | Who writes lyrics: `auto`, `gemini`, `groq`, `ollama`, `manual`. `auto` = the first available in the order gemini → groq → ollama → manual. **Yours is `manual`**, so you always paste by hand even though a Groq key is set. | Set it to `auto` or `groq` to let Groq write the lyrics automatically. |
| `GEMINI_API_KEY` | empty | Enables Google Gemini (free tier). Get a key at https://aistudio.google.com/apikey. | If you want Gemini lyrics. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Which Gemini model. | Only if Google renames models. |
| `GROQ_API_KEY` | empty | Enables Groq (free tier, fast). Get a key at https://console.groq.com/keys. | You have one set. |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Which Groq model. | If Groq retires this model. |
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Address of an Ollama server (an LLM running on your own PC). | Only if you run Ollama elsewhere. |
| `OLLAMA_MODEL` | `llama3.1` | Which Ollama model. | Note: small local models write weak Tamil. |

### Music

| setting | default | what it changes | when to change it |
|---|---|---|---|
| `MUSIC_BACKEND` | `local` | Which backend `--backend auto` means: `local`, `hf_space` or `colab`. | If your GPU is unavailable for a while, set `hf_space`. |
| `ACESTEP_VENV` | `F:\AI automation\paattu-studio\acestep-venv` (the folder next to the repo) | Where the ACE-Step venv is. paattu runs `<this>\Scripts\python.exe`. | If you move the venv. |
| `ACESTEP_ROOT` | `...\paattu-studio\ACE-Step-1.5` | Where the ACE-Step source code is. | If you move it. |
| `PAATTU_MODEL_CACHE` | `...\paattu-studio\model_cache` | Where model weights, caches and temp files go. The ACE-Step process also runs **in** this folder. | If F: is full and you move the cache to another drive. |
| `HF_HOME` | not set | The Hugging Face cache folder for paattu's own process. (The ACE-Step process always uses `PAATTU_MODEL_CACHE\hf`.) | Keep it on F:. |
| `ACESTEP_SPACE` | `ACE-Step/Ace-Step-v1.5` | Which Hugging Face Space the `hf_space` backend calls. | Only if the official Space moves. |
| `HF_TOKEN` | empty | Your Hugging Face access token (a "read" token from https://huggingface.co/settings/tokens). It gives you more free GPU time on the Space. | Set it if you ever use `hf_space`. **Secret.** |
| `PAATTU_DTYPE` | `auto` | Number format for the local model: `auto`, `float32`, `float16`, `bfloat16`. `auto` = bfloat16 on older GPUs like the GTX 1650. | Only if takes come out silent (NaN) and you have enough RAM for `float32`. |

### Scoring and output (optional)

| setting | default | what it changes |
|---|---|---|
| `WHISPER_MODEL` | `auto` | Whisper size: `auto`, `small`, `medium` (any faster-whisper size works). `auto` = `medium` only on CUDA with at least 6 GB VRAM, else `small`. On your PC: `small` on the CPU. |
| `WHISPER_DEVICE` | `auto` | `auto`, `cpu` or `cuda`. `auto` uses CUDA only if torch with CUDA is installed in `.venv` (it isn't on your PC, so whisper runs on the CPU). |
| `ARTIST_NAME` | `paattu-studio` | The "artist" tag written into `final.wav` and `final.mp3`. Set it to your brand name. |
| `PAATTU_DOWNLOADS` | your Windows Downloads folder | Where `--import takes.zip` looks if the file is not in the current folder. |

After any change to `.env`, just run the command again. Nothing needs restarting.

---

## The four ways to get music (backends)

A **backend** is the place where ACE-Step actually runs.

### 1. `local`: your own GPU (the default)

- **How:** paattu starts `acestep-venv\Scripts\python.exe notebooks\colab_generate.py ...` and waits.
- **Model:** `acestep-v15-turbo` (2 billion parameters, "2B"), the version that fits in 4 GB.
- **4 GB settings used automatically:** the text encoder, VAE and main model (DiT) wait in normal RAM and move to the GPU only while they are needed ("CPU offload"). The weights are stored as 8-bit numbers ("int8 quantisation"). One take at a time. bfloat16 numbers (fp16 made silent takes on the GTX 1650).
- **Speed on your GTX 1650:** 5.5 to 7 minutes to load the model (once per run, or once per session with `server start`), then about **2.2 minutes per take** with other apps closed (measured 132 s for 60 s of music), or 6 to 10 minutes per take when RAM is short and Windows pages to disk.
- **Limits:** the generator uses about **10.3 GB of RAM** (16 GB installed, 15.9 GB usable on your PC) because of the offload, and commits about 18 GB including the page file. Close Chrome, Discord and the NVIDIA overlay: they use RAM and 1 to 1.5 GB of VRAM.
- **Good for:** everyday use. Free, no limits, private.

### 2. `hf_space`: the official online demo

- **How:** paattu uses `gradio_client` to call the public Space `ACE-Step/Ace-Step-v1.5` on Hugging Face, one take per call.
- **Model:** `acestep-v15-xl-turbo` (4B, better quality). It is the only model the Space serves, so don't change `--model` here.
- **Limits:** it runs on **ZeroGPU**, shared free GPUs. Each call books about 180 s of GPU time. **Anonymous users run out after about one call per day.** A free account with `HF_TOKEN` gets more. HF PRO gets much more. There may be a queue. If the Space changes its API, the argument mapping in `data\acestep_space_map.yaml` must be updated (`space-info`).
- **Good for:** a quick high-quality take now and then, or when your PC is busy.

### 3. `colab`: Google's free cloud GPU (T4, 16 GB)

- **How:** paattu only writes `job.json`. You run the notebook in Colab yourself, download `takes.zip`, and import it.
- **Model:** `acestep-v15-xl-turbo`, falling back to the 2B turbo if it doesn't fit.
- **Steps:**
  1. `python -m paattu resume RUN --backend colab` (this writes `runs\...\job.json`).
  2. Open https://colab.research.google.com → **File → Upload notebook** → `notebooks\acestep_colab.ipynb`.
  3. **Runtime → Change runtime type → T4 GPU → Save.**
  4. Optional: set `USE_DRIVE = True` in cell 2, so the weights are kept on your Google Drive for next time.
  5. **Runtime → Run all.** Cell 4 shows a **Choose files** button: pick the run's `job.json`.
  6. When cell 7 downloads `takes.zip`, go back to your PC:
     `python -m paattu resume RUN --import takes.zip`
     (It looks in the current folder and in Downloads, including renamed copies like `takes (1).zip`.)
- **Which code runs:** the notebook downloads `colab_generate.py` from GitHub (branch `main`). If GitHub can't be reached, it uses the copy inside the notebook. So push your code changes to `main` before you use Colab.
- **Limits:** about 12 hours per session at most, a disconnect after about 90 minutes idle, a daily GPU quota that changes, and a limit on sessions open at once. Everything in `/content` is lost when the session ends, so download `takes.zip` straight away. The first run downloads 10 to 20 GB of weights.
- **Good for:** many takes, or full-length (3 minute) songs that would take hours on the GTX 1650.

### 4. Manual audio import

- **How:** `generate --import FILE` / `resume --import FILE` take any zip with audio files (`.wav`, `.flac`, `.mp3`) and put them in `takes\` as `take_01.wav`, `take_02.wav`... (the number comes from the file name). Then score and pick work as usual.
- **The catch:** the run must already have a `job.json` (write it with `--backend colab`). If the zip has a `meta.json`, it must belong to this run and match its seeds. If the zip has **no** `meta.json`, paattu only warns ("could not check that it belongs to this run") and imports anyway.
- **Good for:** takes made with ACE-Step somewhere else (another PC, ACE-Step's own UI). Only import audio you have the right to sell. See [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md): no Suno free-tier audio.
- A dedicated "Suno import" does not exist. See [11_ROADMAP.md](11_ROADMAP.md).

### Comparison

**Which to use:**

| your situation | use |
|---|---|
| Normal day on the GTX 1650 | `local` with `--takes 2` |
| Full-length song (180 s) or 4+ takes | `colab` |
| Want the best quality for one important song | `hf_space` (XL) or `colab` (XL) |
| GPU busy (gaming, video editing) | `colab` or `hf_space` |
| No internet | `local` |

**How the four compare:**

| | local | hf_space | colab | manual import |
|---|---|---|---|---|
| cost | free | free (with limits) | free (with limits) | free |
| model | 2B turbo | XL turbo (4B) | XL turbo (falls back to 2B) | whatever made the audio |
| speed per 60 s take | usually 1–5 min with the worker warm (GTX 1650); 7.5 min once | a few minutes, including the queue | about 70 s after setup | – |
| daily limit | none | very small without a token | changes daily | none |
| needs internet | only the first download | yes | yes | no |
| hands-on work | none | none | upload/download by hand | prepare the zip |
| reproducible (same seed) | yes | yes | yes | no |
