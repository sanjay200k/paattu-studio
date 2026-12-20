# paattu-studio

A Python pipeline that turns a short **brief** into a finished **Tamil song or instrumental**. It uses only free tools whose licences allow selling the result.

```
brief.yaml ─► lyrics (LLM or manual paste) ─► lyrics QA ─► ACE-Step 1.5 (N takes) ─► whisper + loudness scoring
          ─► pick best ─► master (-14 LUFS) ─► final.wav / final.mp3 ─► watermarked preview ─► lyric videos ─► report.md
```

**New here? Start with [How it works: the big picture](docs/big_picture.md), then the [recipes](docs/recipes.md).** Full documentation: [docs/00_START_HERE.md](docs/00_START_HERE.md)

## Quick start (Windows, PowerShell)

Type these in **PyCharm's Terminal tab**. The terminal is only for commands: briefs, lyrics and Tamil text go into files. Read the [golden rules](docs/00_START_HERE.md#golden-rules) first.

```powershell
cd "F:\AI automation\paattu-studio\Main_content"
.venv\Scripts\Activate.ps1
chcp 65001
python -m paattu doctor
python -m paattu server start                      # once per session: keeps ACE-Step loaded
python -m paattu new-brief                         # answer the questions -> briefs\<name>.yaml
python -m paattu make briefs\birthday-divya.yaml --takes 2 --clarity
python -m paattu listen <run id>                   # rate the takes 1-5 (rated takes rank first)
python -m paattu pick <run id> <take>
python -m paattu deliver <run id>                  # runs\<run>\deliver\: files to send + WhatsApp messages
python -m paattu server stop                       # frees ~10 GB of RAM
```

Many songs at once: `python -m paattu batch briefs\order_*.yaml --takes 2` (all lyrics first, then unattended generation).

The first-time install (Python 3.11, ffmpeg, the main `.venv`, the separate ACE-Step venv and the model cache on F:) is in [docs/04_SETUP_AND_CONFIG.md](docs/04_SETUP_AND_CONFIG.md).

## Docs

| doc | contents |
|---|---|
| [Big picture](docs/big_picture.md) | The whole program in plain words, with one diagram |
| [Recipes](docs/recipes.md) | Copy-paste steps: Tamil song, English song, resume, play, deliver |
| [Beginner mistakes](docs/beginner_mistakes.md) | What you see, why, and the fix |
| [00 Start here](docs/00_START_HERE.md) | What it is, quick start, map of the docs |
| [01 How it works](docs/01_HOW_IT_WORKS.md) | Every pipeline stage, run folder lifecycle, resume |
| [02 Folders and files](docs/02_FOLDERS_AND_FILES.md) | Repo tree, run folder contents, what you may edit |
| [03 Commands](docs/03_COMMANDS.md) | Every command and flag, with examples |
| [04 Setup and config](docs/04_SETUP_AND_CONFIG.md) | Install from zero, `.env` settings, backends compared |
| [05 Briefs, presets, lyrics](docs/05_BRIEFS_PRESETS_LYRICS.md) | Brief fields, all presets, writing lyrics by hand |
| [06 Quality and scoring](docs/06_QUALITY_SCORING.md) | Score, PASS/FAIL bar, reading reports, fixing failures |
| [07 Code guide](docs/07_CODE_GUIDE.md) | Modules, the ACE-Step subprocess, tests, recipes |
| [08 Troubleshooting](docs/08_TROUBLESHOOTING.md) | Known errors: symptom → cause → fix |
| [09 Glossary](docs/09_GLOSSARY.md) | Every technical term in plain English |
| [10 Licensing and rules](docs/10_LICENSING_AND_RULES.md) | What you may sell, what not to use, what to tell customers |
| [11 Roadmap](docs/11_ROADMAP.md) | What is built, known issues, what is not verified, what is next |

**All docs in one file:** [docs/paattu-studio-guide.pdf](docs/paattu-studio-guide.pdf) (A4, with contents, diagrams and every `--help`), or [docs/paattu-studio-guide.html](docs/paattu-studio-guide.html) for the browser. Rebuild both after a docs change with `python scripts\build_docs_pdf.py`.

## Licensing in one paragraph

Music comes only from **ACE-Step 1.5 (MIT)**. Don't use Suno free-tier output or Meta MusicGen weights (both non-commercial). No film tunes, no imitation of real singers, and no real singer, composer or film names in briefs. Details: [docs/10_LICENSING_AND_RULES.md](docs/10_LICENSING_AND_RULES.md).

## Tests

```powershell
python -m pytest
```

No GPU or network is needed.

**English songs** work only as a workaround today (`language: tanglish`; the score says FAIL): see [recipe C](docs/recipes.md#c-make-an-english-song).
