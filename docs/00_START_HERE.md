# Start here

## What is paattu-studio?

- paattu-studio is a Python program that makes **custom Tamil songs**. "Paattu" (பாட்டு) means "song".
- You describe the song in a small text file called a **brief** (who it is for, the occasion, three memories, the style).
- The program writes **Tamil lyrics**, checks them, and then makes the **music and singing** with a free AI music model called **ACE-Step 1.5**.
- It makes several versions ("takes"), listens to each one with a speech-recognition model (**whisper**), and ranks them.
- You pick the best take, and the program turns it into finished files you can deliver. It only uses free tools whose licences allow you to sell the result.

## What goes in, what comes out

**In:** one brief file, for example `briefs\example_birthday.yaml`:

```yaml
recipient_name: Priya
tamil_name: "பிரியா"
occasion: 25th birthday
memories: ["college canteen chai", "Kodaikanal rain trip", "exam notes for everyone"]
preset: birthday
```

**Out:** a **run folder** such as `runs\20261216-123731_birthday-priya\`. Its `final\` folder holds:

| file | what it is |
|---|---|
| `final.wav` | The finished song. Studio quality (48 kHz, 24-bit). |
| `final.mp3` | The same song as a 320 kbps MP3, for sending to the customer. |
| `preview.mp3` | A 20-second sample with a beep every 6 seconds (a "watermark"), so you can show it before the customer pays. |
| `video_9x16.mp4` | A tall lyric video for Instagram Reels / YouTube Shorts / WhatsApp status. |
| `video_16x9.mp4` | A wide lyric video for YouTube. |
| `lyrics.ta.txt`, `lyrics.tanglish.txt` | The lyrics in Tamil script and in Tanglish (Tamil written with English letters). |

The run folder also has `report.md`, a short report that says **PASS** or **FAIL** for each quality check.

## Quick start (about 10 minutes of typing, then waiting)

This assumes the setup in [04_SETUP_AND_CONFIG.md](04_SETUP_AND_CONFIG.md) is already done on your PC (it is, on your GTX 1650 PC).

**Be honest with yourself about time:** on the GTX 1650 the model needs about **6 minutes to load**, then one 60-second take takes about **2 to 3 minutes** with other apps closed (measured: 132 s), or 6 to 10 minutes if a browser is open and RAM runs out (your first real run made 2 takes in 24 minutes). Close other apps, use `--takes 2` while you learn, and start `python -m paattu server start` once per session so the model loads only once.

1. Open **PowerShell** (or the Terminal tab in PyCharm).

2. Go to the project folder. The quotes are needed because the path has a space:

   ```powershell
   cd "F:\AI automation\paattu-studio\Main_content"
   ```

3. Turn on the project's Python environment (the "venv"). Your prompt then starts with `(.venv)`:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

4. Make Tamil letters show correctly in this window:

   ```powershell
   chcp 65001
   ```

5. Check that everything is ready. Every important line should say `OK`:

   ```powershell
   python -m paattu doctor
   ```

6. Start the ACE-Step worker once per session, so the model (about 6 minutes to load) stays loaded for every song you make today:

   ```powershell
   python -m paattu server start
   ```

7. Make a whole song from the example birthday brief (`--clarity` sings 10 % slower with clearer diction):

   ```powershell
   python -m paattu make briefs\example_birthday.yaml --takes 2 --clarity
   ```

8. Follow the screen. With your current `.env` (`LYRICS_BACKEND=manual`) this happens:
   1. Notepad opens `prompt.txt` and `response.txt`.
   2. Copy all of `prompt.txt` into any free chatbot (Gemini, ChatGPT, Claude...).
   3. Paste the chatbot's reply into `response.txt`, below the lines that start with `#`. Save.
   4. Press **Enter** in PowerShell.
   5. The lyrics and the QA result are printed. QA means "quality assurance": an automatic check of the lyrics. Type `y` to approve.
   6. Wait while the takes are generated (about 11 minutes for 2 takes including the model load, or about 5 minutes if the server is already running; an ETA line tells you).
   7. Wait while the takes are scored (about 2 to 4 minutes on the CPU).
   8. paattu asks "Listen to the top takes and rate them now?". Press Enter: each take opens in your music player, and you rate **clarity** and **overall** from 1 to 5. Your ratings decide the ranking.
   9. A table of the top takes appears. Press **Enter** to accept the best one, or type another take number.
   10. The song is mastered, and the preview (starting at the first chorus) and videos are made.

9. Read the result:

   ```powershell
   python -m paattu report
   ```

10. Open the files, and stop the worker when you are done for the day (it frees about 10 GB of RAM):

   ```powershell
   explorer runs
   python -m paattu server stop
   ```

**If it stops** for any reason (you pressed `q`, a crash, you closed the window), it prints a `resume` command. Run it to carry on from where it stopped, for example:

```powershell
python -m paattu resume 123731
```

**Several songs?** Write one brief per song (`python -m paattu new-brief`), then let `batch` do the waiting: it asks for all the lyrics approvals first, then generates every song unattended and scores them:

```powershell
python -m paattu batch briefs\order_*.yaml --takes 2 --clarity
```

## Map of the docs

| doc | read it when |
|---|---|
| [01_HOW_IT_WORKS.md](01_HOW_IT_WORKS.md) | You want to understand each step from brief to final song. |
| [02_FOLDERS_AND_FILES.md](02_FOLDERS_AND_FILES.md) | You want to know what a file or folder is, and whether you may edit it. |
| [03_COMMANDS.md](03_COMMANDS.md) | You need the exact command, flag or example. |
| [04_SETUP_AND_CONFIG.md](04_SETUP_AND_CONFIG.md) | You set up a new PC, change `.env`, or choose a music backend. |
| [05_BRIEFS_PRESETS_LYRICS.md](05_BRIEFS_PRESETS_LYRICS.md) | You write a brief, choose a preset, or write lyrics by hand. |
| [06_QUALITY_SCORING.md](06_QUALITY_SCORING.md) | A take says FAIL, or you want to read `scores.csv` / `report.md`. |
| [07_CODE_GUIDE.md](07_CODE_GUIDE.md) | You want to read or change the Python code. |
| [08_TROUBLESHOOTING.md](08_TROUBLESHOOTING.md) | Something is broken. Look up the error message here first. |
| [09_GLOSSARY.md](09_GLOSSARY.md) | You meet a word you don't know (LUFS, VRAM, seed...). |
| [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md) | Before you sell a song, or before you add a new tool. |
| [11_ROADMAP.md](11_ROADMAP.md) | You want to know what is built and what comes next. |
