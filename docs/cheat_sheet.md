# Cheat sheet

All commands run in **PyCharm's Terminal tab**. Details: [Recipes](recipes.md), [Beginner mistakes](beginner_mistakes.md).

> **Golden rules.** 1. **Terminal = only commands** (`python -m paattu ...`), never lyrics, YAML or chatbot text. 2. **Tamil, YAML and lyrics = files in PyCharm**, saved with Ctrl+S. 3. **"Enter" means the key**, never type the word. 4. **Check the run id in the path before you paste** (`115951`).

## Daily commands

| # | what | type this |
|---|---|---|
| 1 | Go to the project folder (a new window only) | `cd "F:\AI automation\paattu-studio\Main_content"` |
| 2 | Turn on the venv, show Tamil letters | `.venv\Scripts\Activate.ps1` then `chcp 65001` |
| 3 | Load the model once (6 to 7 min) | `python -m paattu server start --wait` |
| 4 | Write the brief (answer the questions) | `python -m paattu new-brief` |
| 5 | Make the song | `python -m paattu make briefs\birthday-divya.yaml --takes 2 --clarity` |
| 6 | Rate the takes again (optional) | `python -m paattu listen 115951` |
| 7 | **No `final\` folder**, or you want another take: `pick RUN N` | `python -m paattu pick 115951 2` |
| 8 | Make the folder to send | `python -m paattu deliver 115951` |
| 9 | Open it | `explorer "runs\20261218-115951_birthday-divya\deliver"` |
| 10 | End of the day: free the RAM | `python -m paattu server stop` |

`115951` is the run id: the time part of the run folder name. `python -m paattu runs` lists them.

**English song:** use [recipe C](recipes.md#c-make-an-english-song): `language: tanglish`, no `--clarity`. It says FAIL (whisper listens for Tamil): judge by ear.

## Common errors

| you see | fix |
|---|---|
| `No module named paattu` | Wrong folder or venv. Do steps 1 and 2 again. |
| Tamil shows as `????` | Type `chcp 65001` in this window. |
| `Not accepted: response.txt contains ...` | You pasted the prompt or terminal text. Keep only the chatbot's reply, save, press Enter. |
| `Press the Enter key, don't type it.` | You typed "Enter". Press the key instead. |
| A take is very slow, or `CUDA out of memory` | Close the browser and other apps. Use `--takes 2`. |

## Where the outputs are

| what | where |
|---|---|
| PASS/FAIL report | `runs\<run>\report.md` (or `python -m paattu report`) |
| Files to play | `runs\<run>\final\`: `final.mp3`, `preview.mp3`, `video_9x16.mp4` |
| Files to send | `runs\<run>\deliver\`: `preview.mp3` + `preview_message.txt` before payment; the rest + `whatsapp_message.txt` after |
