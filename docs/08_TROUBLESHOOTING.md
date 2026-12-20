# Troubleshooting

Each problem is written as **Symptom → Cause → Fix**. Most of them really happened on your PC.

Before anything else, run:

```powershell
cd "F:\AI automation\paattu-studio\Main_content"
.venv\Scripts\Activate.ps1
python -m paattu doctor
```

Half of all problems show up there as `MISSING`.

---

## Beginner mistakes

The ten most common mistakes have their own page, with the exact fix for each: [Beginner mistakes](beginner_mistakes.md). For example: text pasted into the terminal, the wrong `response.txt`, ratings not saved, no `final\` folder. This page is for the more technical problems.

---

## "No module named paattu"

**Symptom**

```
PS C:\Users\you> python -m paattu doctor
C:\...\python.exe: No module named paattu
```

**Cause:** one of these:
- PowerShell is in the wrong folder. A new PowerShell window starts in `C:\Users\<you>`, and from there Python cannot find paattu. You must `cd` to the project folder first, in every new window. `python -m paattu` only works from the folder that **contains** the `paattu\` folder, which is `Main_content`. It does not work from `F:\AI automation\paattu-studio` or from inside `Main_content\paattu`.
- The wrong Python is running: the system Python, the ACE-Step venv, or PyCharm with a different interpreter.

**Fix**

```powershell
cd "F:\AI automation\paattu-studio\Main_content"
.venv\Scripts\Activate.ps1
python -c "import sys; print(sys.executable)"
```

The last line must print `F:\AI automation\paattu-studio\Main_content\.venv\Scripts\python.exe`. In PyCharm, set the interpreter to that file (File → Settings → Project → Python Interpreter), and close and reopen the Terminal tab.

---

## Wrong folder or wrong venv (other forms)

**Symptoms**
- `ModuleNotFoundError: No module named 'typer'` (or `rich`, `pydantic`, `faster_whisper`).
- `Activate.ps1 cannot be loaded because running scripts is disabled on this system`.
- `doctor` shows `python 3.13` or `3.14`.
- Packages were installed, but paattu still can't find them.

**Cause:** the commands ran with a Python that is not `.venv`, or the packages went into another Python (often the ACE-Step venv, or the global Python).

**Fix**

```powershell
# allow venv activation scripts (once per Windows user)
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

cd "F:\AI automation\paattu-studio\Main_content"
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Rules to remember:
- `(.venv)` at the start of the prompt = the right venv.
- **Never** `pip install` paattu's requirements into `acestep-venv`, and never install ACE-Step into `.venv`.
- If `.venv` is broken, delete it and make it again: `Remove-Item -Recurse -Force .venv`, then `py -3.11 -m venv .venv` and install again.

---

## Tamil shows as ???? or broken letters in PowerShell

**Symptoms**
- Lyrics print as `????????` or empty boxes `□□□`.
- Letters appear split apart (vowel signs separated from consonants).
- `UnicodeEncodeError: 'charmap' codec can't encode characters`.

**Cause:** the Windows console uses an old code page (a table of characters, often 437 or 1252) that has no Tamil, or the terminal font has no Tamil letters. Split letters are a font/rendering limit of the old console window.

**Fix**
1. Switch the window to UTF-8 (code page 65001) before running paattu:

   ```powershell
   chcp 65001
   ```

   (paattu also does this for its own output, but other programs and your own `python -c` commands need it.)
2. Use a font with Tamil letters. In **Windows Terminal**: Settings → your PowerShell profile → Appearance → Font face → **Nirmala UI** (or another font with Tamil). In PyCharm: Settings → Editor → Color Scheme → Console Font.
3. Prefer **Windows Terminal** or PyCharm's terminal over the old blue "Windows PowerShell" window. They draw Tamil letters correctly.
4. If it still looks bad, don't print the lyrics. Read them in Notepad or PyCharm instead:

   ```powershell
   python -m paattu make briefs\example_birthday.yaml --no-preview-text
   ```

5. For your own Python one-liners, set `$env:PYTHONIOENCODING = "utf-8"` first.

The files themselves are always fine (they are saved as UTF-8). Only the display is wrong.

---

## "could not parse lyrics response"

**Symptom**

```
ERROR: could not parse lyrics response: use JSON {"tamil", "tanglish"}, two blocks split by '=== TANGLISH ===', or a single block of Tamil or Tanglish lyrics
```

**Cause:** the text in `response.txt` matches none of the accepted formats. Common reasons:
- The chatbot added text around the lyrics ("Here are your lyrics!...") **and** the reply is not JSON.
- The separator line is written differently, for example `Tanglish version:` or `--- TANGLISH ---`.
- Only one or two lines and no section tags, so it doesn't look like lyrics.
- Broken JSON (a missing quote or comma), so the JSON format fails, and then the text formats don't match either.

**Since v0.2.1** a different message, `Not accepted: response.txt contains the prompt (prompt.txt), not the chatbot's reply` or `... text copied from the PowerShell terminal`, means you pasted the prompt or terminal lines. Delete everything below the `#` lines and paste only the chatbot's reply.

**Fix**
1. Open `runs\...\response.txt` (the run whose id paattu shows).
2. Delete everything that is not lyrics (greetings, explanations, notes at the end).
3. Make sure the Tamil block comes first, then a line that is exactly `=== TANGLISH ===`, then the Tanglish block. Each section tag goes on its own line.
4. Save and continue:

   ```powershell
   python -m paattu resume 115951
   ```

Or skip `response.txt`: paste the Tamil lyrics into `lyrics.ta.txt` and the Tanglish into `lyrics.tanglish.txt` yourself, then `resume`. All formats are shown in [05_BRIEFS_PRESETS_LYRICS.md](05_BRIEFS_PRESETS_LYRICS.md).

---

## Name QA false fail

**Symptom**

```
  ERROR tamil: [chorus] #2 mentions 'Priya' 0x (need >= 2)
Lyrics QA FAILED
```

...even though the chorus clearly has `பிரியா பிரியா`.

**Cause:** QA looked for a spelling that is not the one in the lyrics. Older versions looked for the English-letter name inside the Tamil-script chorus, which can never match. The current version handles this:
- With `tamil_name` in the brief, QA looks for exactly that Tamil spelling. If the lyrics use another spelling (`ப்ரியா` vs `பிரியா`), it's still an error.
- Without `tamil_name`, QA tries the LLM's spelling and several guessed spellings, and only **warns** if none match.
- Punctuation like `பிரியா...` or `பிரியா,` is ignored.

**Fix**
1. Add the exact spelling used in the lyrics to the brief, and to the run's copy if the run already exists:

   ```yaml
   tamil_name: "பிரியா"
   ```

   (Edit `runs\<run>\brief.yaml` for the existing run.)
2. Or make the lyrics use the same spelling as `tamil_name`.
3. Then re-check: press `r` at the prompt, or run `python -m paattu resume RUN` (your run id).
4. If you are sure the lyrics are right, answer `y` (yes-anyway) or add `--override-qa`. The report will say "QA overridden by user".

---

## HF Space: "Model not fully initialized" or ZeroGPU quota

**Symptoms**

```
ERROR: Space call failed for take 1: ... You have exceeded your ZeroGPU quota ...
Tip: try --backend local or --backend colab.
```

or

```
ERROR: Space call failed for take 1: ... Model not fully initialized ...
```

**Cause**
- **ZeroGPU quota:** the Space runs on shared free GPUs. Each call books about 180 s of GPU time. Anonymous users get roughly one call per day. A free account token gets more.
- **Model not fully initialized:** the Space only has `acestep-v15-xl-turbo` loaded. Asking for another model (for example `--model acestep-v15-turbo` with `--backend hf_space`) gives this error. It can also appear while the Space is waking up.

**Fix**
1. Put your Hugging Face read token in `.env` (from https://huggingface.co/settings/tokens):

   ```
   HF_TOKEN=<your token>
   ```

2. Don't pass `--model` with `hf_space`. The default (XL turbo) is the right one.
3. Wait for the quota to reset (it refills over hours), or switch backend:

   ```powershell
   python -m paattu resume RUN --backend local
   python -m paattu resume RUN --backend colab
   ```

4. If the error is about arguments, the Space may have changed its API. Run `python -m paattu space-info` and compare with `data\acestep_space_map.yaml`.

---

## Colab: Python 3.13 vs ace-step needs < 3.13

**Symptom** (in the Colab setup cell)

```
ERROR: Package 'ace-step' requires a different Python: 3.13.x not in '<3.13,>=3.11'
```

**Cause:** Colab's built-in Python is 3.13. ACE-Step 1.5 only supports 3.11 and 3.12. Older versions of the notebook installed into Colab's own Python.

**Fix:** upload the **current** `notebooks\acestep_colab.ipynb` from this repo again (File → Upload notebook). Its setup cell (cell 3) builds a separate **Python 3.11** venv in `/content/acevenv` with `uv`, and runs ACE-Step there. It ends with `ACE-Step OK`. Then Runtime → Run all.

---

## Colab: "Too many sessions"

**Symptom:** Colab says you have too many active sessions and won't start a new runtime, or "Cannot connect to GPU backend".

**Cause:** free Colab allows only a few runtimes at once and has a daily GPU quota. Old tabs or notebooks you forgot about still hold sessions.

**Fix**
1. In Colab: **Runtime → Manage sessions** → **Terminate** the sessions you don't need. Close old Colab tabs.
2. If the GPU quota is used up ("cannot connect to GPU backend"), wait a few hours, or try another Google account.
3. Download `takes.zip` as soon as cell 7 finishes. A terminated session deletes `/content`.
4. Set `USE_DRIVE = True` in cell 2 so the 10 to 20 GB of weights are not downloaded again next session.

---

## CUDA out of memory on the 4 GB GTX 1650

**Symptoms**
- In the log: `CUDA out of memory on take_01; fallback: inference steps 8 -> 4` (the automatic fallback is working).
- In the report: `OOM fallback: duration 60 s -> 45 s (song 60 s)`, so the take is shorter than wanted.
- `take 1/2 FAILED after 4 attempt(s), skipped: OutOfMemoryError ...`
- `ERROR: local generation produced no takes (exit 1). Last log lines: ...`
- The PC freezes or is very slow during "loading acestep-v15-turbo".

**Cause:** 4 GB of VRAM is the bare minimum for ACE-Step. Other programs also use VRAM: Chrome, Edge, Discord and the NVIDIA overlay use 1 to 1.5 GB. Because of the CPU offload, the generator also needs about 10.3 GB of normal RAM (measured; your PC has 16 GB installed, 15.9 GB usable). If RAM is full, Windows swaps to disk and everything crawls: a take that needs 132 s with apps closed took 383 to 629 s in your first real run.

**Fix**
1. Close Chrome/Edge, Discord, games, the NVIDIA overlay (GeForce Experience → Settings → In-game overlay: off) and other heavy apps.
2. Check free VRAM: `python -m paattu doctor` (the VRAM line shows "GB free now"), or `nvidia-smi`. You want about 3.5 GB free.
3. Make fewer, shorter takes:

   ```powershell
   python -m paattu generate RUN --takes 2
   python -m paattu generate RUN --takes 2 --steps 4
   ```

   And use `length: short` (60 s), not `full`, in the brief.
4. Read the end of `runs\<run>\local_generate.log` for the real error.
5. For full-length songs, use Colab (16 GB GPU): `python -m paattu resume RUN --backend colab`.

**Related: silent takes / NaN**

```
Generation produced NaN or Inf latents ... float16
```

This is float16 overflow on GPUs older than RTX 30xx. Keep the default (`PAATTU_DTYPE` unset or `auto`, which uses bfloat16). The generator also reloads once in float32 automatically. Set `PAATTU_DTYPE=float32` only if you have plenty of free RAM. (ACE-Step's own hint mentions `ACESTEP_DTYPE`, but nothing reads that variable.)

---

## RAM full: the PC or the takes are very slow

**Symptoms**
- A 60-second take takes 6 to 10 minutes instead of 1 to 2.
- Task Manager → Performance → Memory shows 15+ GB of 15.9 GB in use.
- The mouse, browser or music player stutters while paattu generates.

**Cause:** the ACE-Step worker (`server start`) or a generation keeps about **10 GB of RAM** in use (measured 10.3 to 10.7 GB). Your PC has 15.9 GB. Brave, Chrome, WhatsApp Desktop, Discord and other apps easily use the other 5 GB. Then Windows moves memory to the page file on disk, and everything gets 3 to 5 times slower.

**Fix**
1. Close Brave (and other browsers), WhatsApp Desktop, Discord, games and the NVIDIA overlay before you generate. Check they are really closed (not just in the system tray): Task Manager → Processes.
2. Listen to takes with the normal music player, not in a browser tab.
3. When you are done generating for a while, run `python -m paattu server stop`. It frees the 10 GB at once.
4. Use `--takes 2`, and `length: short`.

---

## The first job after a break is slow

**Symptom:** the worker is running and the model is loaded, but the first take after a break takes 4 to 5 minutes (measured: 283 s) instead of about 1 minute (63 s). The next take is fast again.

**Cause:** while the worker waited and you used other programs, Windows moved the worker's memory to the page file on disk, because RAM was short (only 0.7 to 1 GB was free). The first take reads it back from disk. This is Windows memory management, not a paattu bug.

**Fix**
- Close other apps before you start the next song (see "RAM full" above). Then the worker's memory stays in RAM.
- Accept the slower first take, or `server stop` and `server start --wait` again before a batch of songs (that takes about 6.5 minutes, so it is only worth it before several songs).

---

## git: embedded repository warning

**Symptom**

```
warning: adding embedded git repository: ACE-Step-1.5
hint: You've added another git repository inside your current repository.
```

Or GitHub shows `ACE-Step-1.5` as an empty, unclickable folder. Or `git status` shows `acestep-venv\`, `model_cache\` with thousands of files.

**Cause:** ACE-Step was cloned (or the venv / model cache was created) **inside** `Main_content`, and `git add .` picked it up. A folder with its own `.git` inside your repo becomes a broken "submodule" pointer. Big folders like the venv must never be committed.

**Fix**

```powershell
cd "F:\AI automation\paattu-studio\Main_content"

# 1. take it out of git's index (keeps the files on disk)
git rm -r --cached ACE-Step-1.5

# 2. move it next to the repo, where paattu expects it
Move-Item ACE-Step-1.5 "F:\AI automation\paattu-studio\ACE-Step-1.5"

# 3. check .gitignore has these lines (it already does in this repo)
#    ACE-Step-1.5/   acestep-venv/   model_cache/   tools/   .venv/   .env   runs/*

git status
git commit -m "Remove embedded ACE-Step repo"
```

Do the same for `acestep-venv`, `model_cache` or `tools` if they were added. If they were already **pushed** to GitHub, the commit above removes them from the current version. Note that `.env` must never be committed. If a key was ever pushed, create a new key on the provider's site and delete the old one.

---

## Other problems

| symptom | cause | fix |
|---|---|---|
| `ERROR: run 'priya' not found; ambiguous: [...]` | Several run folders contain "priya". | Use a unique part: `123731`. |
| `ERROR: ffmpeg failed (1): ...` or `ffmpeg/ffprobe MISSING` | ffmpeg not on PATH, or a broken input file. | `winget install Gyan.FFmpeg`, then open a new PowerShell. Check that the take plays. |
| `response.txt has no lyrics yet (only # comment lines).` | The reply was not saved, or was pasted inside the comment lines. | Paste **below** the `#` lines, then Ctrl+S in Notepad. |
| `gemini HTTP 429` / `groq HTTP 429` | Free API rate limit. | Wait a minute. paattu falls through to the next backend (finally manual). |
| `gemini HTTP 400` / `401` / `groq HTTP 401` | Wrong or expired key. | Make a new key and update `.env`. |
| `video skipped: could not download Noto Sans Tamil` | No internet on the first video. | Connect once, or put `NotoSansTamil-Regular.ttf` in `assets\fonts\`. |
| Video text shows boxes | A broken or partial font download. | Delete `assets\fonts\*.ttf`. It downloads again on the next `pick`. |
| `note: no lyric line matched the transcript` | Whisper heard too little to align the lines. | The video uses evenly spaced lines. Check it, or pick a clearer take. For an **English song** this is normal (run 220007): another take won't help. |
| `FAIL` with `0%` recall on an English song | Whisper always listens for Tamil. | Judge by ear. See [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md#english-songs-always-say-fail). |
| `video skipped: path is on mount 'F:', start on mount 'C:'` | The run folder is on another drive than the project. | Keep runs in the project's `runs\` folder. |
| `demucs not installed - skipping stems` | Optional package missing. | `pip install -r requirements-gpu.txt` in `.venv`. |
| `takes.zip belongs to run 'X', not 'Y'` | The zip was imported into the wrong run. | Run the command that the message prints. |
| `takes.zip was made from an older job.json of this run` | `generate --backend colab` was run again (new seeds) after the Colab job. | Upload the current `job.json` to Colab and generate again. |
| `... not found (also looked in C:\Users\...\Downloads; takes*.zip there: none)` | The zip is somewhere else. | Give the full path: `--import "D:\somewhere\takes.zip"`. |
| `N of M takes were made; missing: take_03.` | One take failed (out of memory, Space error, Ctrl+C). The finished takes are kept. | `python -m paattu resume <run>` makes only the missing takes, with the same seeds. |
| `Archived the previous takes ... to ...\archive\<time>` | Not an error: regenerating keeps the old takes. | Delete `RUN\archive\` when you don't need them. `--replace` deletes instead of archiving. |
| `server: not running (stale)` in `server status` | The worker crashed or the PC slept; its heartbeat is older than 30 s. | paattu ignores it and loads the model itself. `python -m paattu server start` starts a fresh one; read `model_cache\server\server.log` for the reason. |
| `the worker stopped before finishing request ...` | The worker was stopped (`server stop --force`, idle timeout, crash) during a job. | `python -m paattu resume <run>` makes the missing takes. |
| PC is slow while nothing is generating | The worker keeps about 10 GB of RAM while it runs. | `python -m paattu server stop`. It also stops by itself after 120 idle minutes. |
| `FAIL (lenient: pass)` in `runs` | Strict recall < 70 % but lenient recall passes: the misses are sound-alike letters. | Listen (`python -m paattu listen <run>`); see [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md). |
| Whisper scoring is very slow | Whisper runs on the CPU (no torch CUDA in `.venv`). | Normal: about 1 to 3 minutes per minute of audio. Leave it running. |
