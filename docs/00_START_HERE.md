# Start here

> **New to paattu-studio?** Read [How paattu-studio works (the big picture)](big_picture.md) first. For copy-paste steps, use the [recipes](recipes.md). If something goes wrong, look at the [beginner mistakes](beginner_mistakes.md).

## What is paattu-studio?

- paattu-studio is a Python program that makes **custom Tamil songs**. "Paattu" (பாட்டு) means "song". English songs work as a workaround, with limits: see [recipe C](recipes.md#c-make-an-english-song).
- You describe the song in a small text file called a **brief** (who it is for, the occasion, three memories, the style).
- The program writes **Tamil lyrics**, checks them, and then makes the **music and singing** with a free AI music model called **ACE-Step 1.5**.
- It makes several versions ("takes"), listens to each one with a speech-recognition model (**whisper**), and ranks them.
- You pick the best take, and the program turns it into finished files you can deliver. It only uses free tools whose licences allow you to sell the result.

## What goes in, what comes out

**In:** one brief file, for example `briefs\birthday-divya.yaml` (the brief of your first real v0.2 song, shortened):

```yaml
recipient_name: Divya
tamil_name: "திவ்யா"
occasion: 30th birthday
relationship: sister
memories: ["Madurai-la cycle ride", "first salary treat", "terrace-la late night pechu"]
preset: birthday
language: tamil
length: short
```

**Out:** a **run folder** such as `runs\20261218-115951_birthday-divya\`. Its `final\` folder holds:

| file | what it is |
|---|---|
| `final.wav` | The finished song. Studio quality (48 kHz, 24-bit). |
| `final.mp3` | The same song as a 320 kbps MP3, for sending to the customer. |
| `preview.mp3` | A 20-second sample with a beep every 6 seconds (a "watermark"), so you can show it before the customer pays. |
| `video_9x16.mp4` | A tall lyric video for Instagram Reels / YouTube Shorts / WhatsApp status. |
| `video_16x9.mp4` | A wide lyric video for YouTube. |
| `lyrics.ta.txt`, `lyrics.tanglish.txt` | The lyrics in Tamil script and in Tanglish (Tamil written with English letters). Only the ones you gave: run 115951 has only Tamil. An English song has only the second file. |

The run folder also has `report.md`, a short report that says **PASS** or **FAIL** for each quality check, and (after `deliver`) a `deliver\` folder with exactly the files to send plus ready WhatsApp messages.

## Quick start: your daily flow

### Golden rules

> **Read these four before every order.** Each one comes from a real mistake.
>
> 1. **The terminal is only for commands.** Type `python -m paattu ...` lines there, nothing else. Never paste lyrics, YAML or chatbot text into the terminal.
> 2. **Tamil text, YAML and lyrics go into files, opened in PyCharm** (or Notepad): `briefs\*.yaml`, `response.txt`, `lyrics.ta.txt`. Save with Ctrl+S.
> 3. **"Enter" means the Enter key.** When the screen says "press Enter" or shows a value in `[brackets]`, press the key. Never type the word `Enter`.
> 4. **Check the run id in the path before you paste.** paattu shows the run id in big digits (for example `115951`). The `response.txt` you open must be in the folder with that number in its name.

This assumes the setup in [04_SETUP_AND_CONFIG.md](04_SETUP_AND_CONFIG.md) is already done on your PC (it is, on your GTX 1650 PC).

**Time on the GTX 1650:** the model needs about **6 to 7 minutes to load**. Load it once per session with `server start --wait`. After that, one 60-second take takes about **1 to 5 minutes** through the warm worker. Your first real song (run 115951) made 2 takes in **7.2 minutes**: 292 s for the first take (the worker had been idle) and 137 s for the second. Run 220007 needed 72 s and 448 s (8.7 minutes). If RAM is full (a browser open), a take can take 6 to 10 minutes. Close other apps and use `--takes 2`.

### 1. Open the terminal and get ready

Use the **Terminal tab inside PyCharm** (View > Tool Windows > Terminal), with the project open. It already starts in the project folder, and your files are one click away. Avoid a separate Windows PowerShell window: it starts in `C:\Users\...`, where paattu commands fail. If you do use one, type all three lines. The quotes are needed because the path has a space:

```powershell
cd "F:\AI automation\paattu-studio\Main_content"
.venv\Scripts\Activate.ps1
chcp 65001
```

- `cd` goes to the project folder. Every `python -m paattu` command must run from here.
- `Activate.ps1` turns on the project's Python environment (the "venv"). Your prompt then starts with `(.venv)`.
- `chcp 65001` makes Tamil letters show correctly in this window.

If something seems wrong, run `python -m paattu doctor`. Every important line should say `OK`.

### 2. Load the music model once

```powershell
python -m paattu server start --wait
```

This starts the ACE-Step worker in the background and waits until the model is loaded (about 6 to 7 minutes). It stays loaded for every song you make today. It stops by itself after 120 idle minutes.

### 3. Write the brief

```powershell
python -m paattu new-brief
```

Answer the questions. Press the **Enter key** to accept the value in `[brackets]` (don't type the word "Enter": paattu refuses it and asks again). When you leave the Tamil name blank, it shows its guesses, for example `1) திவ்யா   2) திவ்ய   3) டிவ்யா`. Press Enter to take guess 1, type 2 or 3, or type the right spelling. At the end it prints where it saved the brief and the next command:

```
Saved F:\AI automation\paattu-studio\Main_content\briefs\birthday-divya.yaml
Next: python -m paattu make "F:\AI automation\paattu-studio\Main_content\briefs\birthday-divya.yaml" --takes 2
```

### 4. Make the song

```powershell
python -m paattu make briefs\birthday-divya.yaml --takes 2 --clarity
```

`--clarity` sings 10 % slower and asks for clearer words. Then follow the screen. With your current `.env` (`LYRICS_BACKEND=manual`) this happens:

1. **Paste the lyrics.** paattu shows the run id in big digits (for example `115951`) and opens **this run's** `prompt.txt` and `response.txt` in your editor (`--no-open` turns that off). Copy all of `prompt.txt` into any free chatbot (Gemini, ChatGPT, Claude...). Paste **only the chatbot's reply** into `response.txt`, **below** the lines that start with `#`. Save with Ctrl+S, and press the **Enter key** in the terminal. If `response.txt` holds the prompt itself or text copied from the terminal, paattu says `Not accepted` and waits for you to fix it.
2. **Approve.** The lyrics and the QA result are printed (QA = an automatic check of the lyrics). Read them. Type `y` to approve, `r` to check again after you edit the files, or `q` to stop.
3. **Wait.** An ETA line tells you how long. The takes are generated (7.2 and 8.7 minutes for 2 takes in your two real songs), then scored by whisper on the CPU (about 6 minutes).
4. **Listen and rate.** paattu asks "Listen to the top takes and rate them now?". Press Enter. Each take opens in your music player. The player often takes the keyboard, so **click back in the terminal window first**. Then type **clarity** and **overall** from 1 to 5 (Enter skips). Only type a number here, not a command. After each take paattu says `saved: ...` or `skipped`. If nothing was saved, it says so and asks `Rate again?`. Your ratings decide the ranking.
5. **Pick.** A table of the top takes appears. Press **Enter** to accept the best one, or type another take number.
6. The song is mastered, and the preview (starting at the first chorus) and the two videos are made. The end of the screen lists the 3 files to play and the next command:

```
───────────────── Play these before you send anything ─────────────────
  full song:                      "...\runs\20261218-115951_birthday-divya\final\final.mp3"
  preview (send before payment):  "...\runs\20261218-115951_birthday-divya\final\preview.mp3"
  video:                          "...\runs\20261218-115951_birthday-divya\final\video_9x16.mp4"
  No ratings yet: your ears decide, not the score. Rate with python -m paattu listen 115951
When it sounds right: python -m paattu deliver 115951
```

### 5. Play the files, check the report, make the deliver folder

See [Play the songs](#play-the-songs) below. To read the PASS/FAIL report of the latest run:

```powershell
python -m paattu report
```

**FAIL is not the end.** Your first real song (run 115951) says FAIL (whisper heard 62 % of the words, the bar is 70 %), but it sounds good by ear. Your ears decide: see [FAIL but sounds good](06_QUALITY_SCORING.md#fail-but-sounds-good).

When the song sounds right to you, make the folder with everything to send:

```powershell
python -m paattu deliver 115951
```

It makes `runs\<run>\deliver\` with `final.mp3`, both videos, the lyrics, `preview.mp3`, and two ready messages: `preview_message.txt` (send with the preview, before payment) and `whatsapp_message.txt` (send with the full files, after payment).

### 6. Stop the worker at the end of the day

```powershell
python -m paattu server stop
```

This frees about 10 GB of RAM.

**If it stops** for any reason (you pressed `q`, a crash, you closed the window), it prints a `resume` command. Run it to carry on from where it stopped, for example:

```powershell
python -m paattu resume 115951
```

**No `final\` folder?** The pick step did not run. Pick a take yourself: `python -m paattu pick 220007 1` (run id, then take number).

**Want to rate again, or pick another take?** `python -m paattu listen 115951`, then `python -m paattu pick 115951 2`, then `python -m paattu deliver 115951` again.

**Several songs?** Write one brief per song (`python -m paattu new-brief`), then let `batch` do the waiting. It asks for all the lyrics approvals first, then generates every song unattended and scores them. Then `listen` and `pick` each run:

```powershell
python -m paattu batch briefs\order_*.yaml --takes 2 --clarity
```

## Play the songs

All finished files are in the run's `final\` folder. Run these from the project folder. Replace the run folder name with yours (`python -m paattu runs` lists them). `start` opens a file in its normal Windows program.

```powershell
start "runs\20261218-115951_birthday-divya\final\final.mp3"       # the full song
start "runs\20261218-115951_birthday-divya\final\preview.mp3"     # 20 s watermarked sample
start "runs\20261218-115951_birthday-divya\final\video_9x16.mp4"  # tall video (Reels, Shorts, status)
start "runs\20261218-115951_birthday-divya\final\video_16x9.mp4"  # wide video (YouTube)
explorer "runs\20261218-115951_birthday-divya\final"              # open the folder
```

You don't need to type these paths: `make` and `pick` print the full path of each file at the end, and in PyCharm's terminal you can Ctrl+click a path to open it.

**Open the `final\` folder of the newest finished run** (one line, no need to type the run name):

```powershell
explorer (Get-ChildItem runs\*\final\final.mp3 | Sort-Object LastWriteTime | Select-Object -Last 1).Directory.FullName
```

To listen to the raw takes before you pick, use `python -m paattu listen <run>`. It plays them for you. The raw takes are in `runs\<run>\takes\take_01.wav`, `take_02.wav`, ...

## What to deliver to a customer

`python -m paattu deliver RUN` puts every file below into `RUN\deliver\`, with the two messages ready to copy into WhatsApp.

1. **Before payment, send only the preview:** `deliver\preview.mp3` (the same file as `final\preview.mp3`), with the text of `deliver\preview_message.txt`. It is 20 seconds long, starts at the first chorus, and has a beep every 6 seconds (a watermark). Never send `final.mp3`, `final.wav` or the videos before payment.
2. **After payment, send the finished files:**

   | file | for |
   |---|---|
   | `final.mp3` | The song, to play anywhere and share on WhatsApp. |
   | `video_9x16.mp4` | Instagram Reels, YouTube Shorts, WhatsApp status. |
   | `video_16x9.mp4` | YouTube and big screens. |
   | `lyrics.ta.txt` (and `lyrics.tanglish.txt`) | Optional: the lyrics as text. |
   | `final.wav` | Only if the customer asks for studio quality (big file). |

3. **Give the licence wording in writing** (shop listing, invoice or message):

   > This is an original song made for you with AI tools, then checked and finished by us. Licence: for personal use and use on your own channel / social media. Not for resale, not for registering with music distributors or Content ID, and not for TV / film / ad broadcast without a separate agreement. The voice is AI-generated and does not imitate any real singer.

Before you send anything, go through the checklist in [10_LICENSING_AND_RULES.md](10_LICENSING_AND_RULES.md#checklist-before-delivering-a-song): you listened to it yourself, the name sounds right, and `report.md` says PASS (or FAIL for a reason you accept).

## Customer order flow

From a WhatsApp message to a happy customer. paattu does steps 2 to 4. Payment and messages are done by you, outside paattu.

| step | what you do | command | file |
|---|---|---|---|
| 1. Order | The customer writes on WhatsApp. Ask for: the name (and how it is written in Tamil), the occasion, the relation ("best friend"), **three memories**, the style, and 60 s or 3 min. | – | your WhatsApp chat |
| 2. Brief | Type the answers into the brief questions. | `python -m paattu new-brief` | `briefs\<preset>-<name>.yaml` |
| 3. Song | Make the song. Paste and approve the lyrics, then wait. | `python -m paattu make briefs\birthday-divya.yaml --takes 2 --clarity` | `runs\<date-time>_<name>\` |
| 4. Choose | Listen and rate the takes, then pick the best. (`make` asks both. Use these commands to do it again.) | `python -m paattu listen <run>` then `python -m paattu pick <run> <take>` | `runs\<run>\final\` |
| 5. Check | Read the PASS/FAIL report. Listen to the whole song yourself. Check that the name sounds right. | `python -m paattu report <run>` | `runs\<run>\report.md` |
| 6. Preview | Make the deliver folder. Send **only** the preview, with the preview message. It is 20 s with a beep watermark. | `python -m paattu deliver <run>` | `deliver\preview.mp3`, `deliver\preview_message.txt` |
| 7. Payment | The customer pays (UPI or your usual way). Wait until the money has arrived. | – | your payment app |
| 8. Delivery | Send the finished files with the delivery message. It has the licence line (see [What to deliver to a customer](#what-to-deliver-to-a-customer)). | `explorer "runs\<run>\deliver"` | `final.mp3`, `video_9x16.mp4`, `video_16x9.mp4`, `lyrics.ta.txt`, `whatsapp_message.txt` |
| 9. Referral | A day later, ask: did they like it? Can you use it as a sample? Do they know someone with a birthday or wedding coming up? | – | your WhatsApp chat |

**Tips:**

- Write the customer's exact words for the memories into the brief. Real memories make the song personal.
- If the name is said wrongly in every take, see [Name QA false fail](08_TROUBLESHOOTING.md#name-qa-false-fail) and set `tamil_name` in the brief.
- If the customer wants a change, do not edit the old run. Change the brief and run `make` again. Each `make` makes a new run folder.

## Map of the docs

| doc | read it when |
|---|---|
| [big_picture.md](big_picture.md) | You are new, and want to understand the whole program. |
| [recipes.md](recipes.md) | You want the exact steps for a job. |
| [beginner_mistakes.md](beginner_mistakes.md) | You see red text, or something looks wrong. |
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

All of these docs are also in one file: `docs\paattu-studio-guide.pdf` (to print or read offline) and `docs\paattu-studio-guide.html` (for the browser, with search). The guide starts with a one-page **cheat sheet** and ends with an **index**. Rebuild them after a change with `python scripts\build_docs_pdf.py`.
