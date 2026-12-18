# Cheat sheet

One page for every day. All commands run in PowerShell. Details: [Start here](00_START_HERE.md).

## Daily commands

| # | what | type this |
|---|---|---|
| 1 | Go to the project folder | `cd "F:\AI automation\paattu-studio\Main_content"` |
| 2 | Turn on the venv | `.venv\Scripts\Activate.ps1` |
| 3 | Show Tamil letters | `chcp 65001` |
| 4 | Load the model once (6 to 7 min) | `python -m paattu server start --wait` |
| 5 | Write the brief (answer the questions) | `python -m paattu new-brief` |
| 6 | Make the song | `python -m paattu make briefs\birthday-divya.yaml --takes 2 --clarity` |
| 7 | Rate the takes again (optional) | `python -m paattu listen 123731` |
| 8 | Pick another take (optional) | `python -m paattu pick 123731 2` |
| 9 | Open the finished files | `explorer "runs\20261216-123731_birthday-priya\final"` |
| 10 | End of the day: free the RAM | `python -m paattu server stop` |

`123731` is the run id: the time part of the run folder name. `python -m paattu runs` lists them.

## 5 common errors

| you see | fix |
|---|---|
| `No module named paattu` | Wrong folder or venv. Do steps 1 and 2 again. |
| Tamil shows as `????` | Type `chcp 65001` in this window. |
| `could not parse lyrics response` | Delete the chatbot's chat text from `response.txt`. Keep only lyrics. Then `python -m paattu resume <run>`. |
| `CUDA out of memory` or a take is very slow | Close the browser and other apps. Use `--takes 2`. |
| Typed a command at `clarity 1-5:` | Press Enter to skip, or Ctrl+C. Then type the command at the `PS ...>` prompt. |

## Where the outputs are

| what | where |
|---|---|
| Briefs | `briefs\<preset>-<name>.yaml` |
| One song's folder | `runs\<date>-<time>_<preset>-<name>\` |
| Raw takes | `runs\<run>\takes\take_01.wav`, `take_02.wav`, ... |
| PASS/FAIL report | `runs\<run>\report.md` (or `python -m paattu report`) |
| Files for the customer | `runs\<run>\final\`: `preview.mp3` before payment; `final.mp3`, `video_9x16.mp4`, `video_16x9.mp4` after |
