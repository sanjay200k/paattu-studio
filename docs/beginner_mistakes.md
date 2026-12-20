# Beginner mistakes

Every mistake on this page really happened. Almost none of them breaks anything. Find what you see, read why, and copy the fix.

| what you see | go to |
|---|---|
| `No module named paattu` or `Could not find a part of the path` | [1. Wrong window or folder](#1-wrong-window-or-folder) |
| `The term 'recipient_name:' is not recognized` | [2. Text pasted into the terminal](#2-text-pasted-into-the-terminal) |
| `Press the Enter key, don't type it.` | [3. Typed the word Enter](#3-typed-the-word-enter) |
| `response.txt has no lyrics yet` | [4. Wrong response.txt](#4-wrong-responsetxt) |
| `#[intro]` in `response.txt` | [5. A tag stuck to a comment line](#5-a-tag-stuck-to-a-comment-line) |
| `type a number from 1 to 5` again and again | [6. A command typed as a rating](#6-a-command-typed-as-a-rating) |
| `No ratings saved` | [7. The music player took the keyboard](#7-the-music-player-took-the-keyboard) |
| There is no `final\` folder | [8. No final folder](#8-no-final-folder) |
| `server: stopped` | [9. The server stopped by itself](#9-the-server-stopped-by-itself) |
| A key or password is in a screenshot | [10. A secret in a screenshot](#10-a-secret-in-a-screenshot) |

## 1. Wrong window or folder

**You see** one of these:

```text
PS C:\Users\you> python -m paattu runs
...python.exe: No module named paattu
```

```text
Exception calling "WriteAllText" ... "Could not find a part of the path 'C:\Users\you\briefs\...'."
```

**Why:** you opened a new "Windows PowerShell" window. It starts in your home folder, `C:\Users\...`. paattu and the `briefs\` folder are on drive F:.

**Fix:** use PyCharm's Terminal tab, which starts in the right folder. Or type this in the new window:

```powershell
cd "F:\AI automation\paattu-studio\Main_content"
.venv\Scripts\Activate.ps1
chcp 65001
```

**Check:** the prompt must start with `(.venv)` and end with `Main_content>`.

Still not working? See ["No module named paattu"](08_TROUBLESHOOTING.md#no-module-named-paattu).

## 2. Text pasted into the terminal

**You see** many red errors, one for each line:

```text
The term 'recipient_name:' is not recognized as the name of a cmdlet, function, script file, or operable program.
The term 'திவ்யா' is not recognized as the name of a cmdlet, function, script file, or operable program.
Unable to find type [chorus].
```

**Why:** the terminal runs every line as a **command**. A brief and lyrics are text, not commands. They belong in files.

**Fix:** nothing is broken. Type `cls` to clear the screen. Then:

- **Brief:** run `python -m paattu new-brief` and answer the questions. Or open the file in PyCharm, paste there, and save with Ctrl+S.
- **Lyrics:** paste them into the run's `response.txt`, save, and press the Enter key in the terminal.
- To paste a brief into the terminal on purpose, use the block with `@'` and `'@` from [recipe C](recipes.md#c-make-an-english-song).

## 3. Typed the word Enter

**You see:**

```text
Mood [happy]: Enter (happy)
Press the Enter key, don't type it. (Typing "Enter" saves the word Enter as your answer.)
```

**Why:** "press Enter" means the **key** on your keyboard. The key accepts the value in the `[brackets]`.

**Fix:** press the key. paattu asks the same question again, so nothing is lost. Did an old brief save the word? Open it in PyCharm, change `mood: Enter (happy)` to `mood: happy`, save, and run `make` again.

## 4. Wrong response.txt

**You see**, although you pasted the lyrics:

```text
response.txt has no lyrics yet (only # comment lines). Did you save it (Ctrl+S)? Is it the response.txt of THIS run?
```

**Why:** every run folder has its own `response.txt`. You pasted into the file of another run, or you did not save.

**Fix:**

1. Look at the **big digits** on the screen, for example `220007`.
2. Open the file in the folder with **that** number:

   ```powershell
   notepad "runs\20261219-220007_melody-dilshani\response.txt"
   ```

   (The terminal is busy while paattu waits. Open a second Terminal tab in PyCharm with the **+** button for this command.)
3. Paste, save with Ctrl+S, go back to the first tab, and press the Enter key.
4. Clean the wrong file: delete everything below the `#` lines there, and save. If you don't, a later `resume` of that run would use these lyrics.

## 5. A tag stuck to a comment line

**You see** this in `response.txt`, as in your song 220007:

```text
# then press r at the approval prompt to re-check.
#[intro]
[verse]
Island girl with a sunny smile
```

**Why:** you pasted right behind a `#`. paattu skips every line that starts with `#` (a **comment**), so it did not see `[intro]`.

**Fix:** nothing to do. This one is **harmless**. The check only prints a yellow warning, `an instrumental [intro] will be added at generation`, and paattu adds the intro by itself.

But be careful: if a `#` is stuck to `[verse]`, `[chorus]` or a line of the song, that line **is** lost. Delete the `#`, save, and press Enter. Next time, start your paste on a new, empty line.

## 6. A command typed as a rating

**You see:**

```text
  clarity 1-5: python -m paattu pick 123731 1
  type a number from 1 to 5, or press Enter to skip
  clarity 1-5:
```

**Why:** paattu is still asking for a rating. It does not run commands here.

**Fix:** type a number from 1 to 5, or press the Enter key to skip. To stop rating, press **Ctrl+C**; ratings you already finished stay saved. Type your command when you see the normal prompt, `(.venv) PS F:\...>`.

## 7. The music player took the keyboard

**You see** `No ratings saved. Did the music player take the keyboard?`, or a song with no ratings. None of your songs has ratings yet, 115951 and 220007 included.

**Why:** the music player opens in front of the terminal. The numbers you type go to the player.

**Fix:** after the player opens, **click back in the terminal window**. Then type the number. Look for the green word `saved:` after each take. You can rate any song later:

```powershell
python -m paattu listen 220007
```

## 8. No final folder

**You see** `takes\` in the run folder, but no `final\`. Or `deliver` says:

```text
ERROR: no ...\final\final.mp3: pick a take first (python -m paattu pick RUN N)
```

**Why:** the **pick** step did not run. The takes are ready, but nobody chose one. This happens when you close the window or press Ctrl+C during the rating.

**Fix:** choose a take yourself. Here `220007` is the run id and `1` is the take number:

```powershell
python -m paattu pick 220007 1
```

It takes about a minute. Then `final\` is there.

## 9. The server stopped by itself

**You see** `server: stopped` or `server: not running (stale)` when you type `python -m paattu server status`. Or `make` loads the model again and takes 7 minutes longer.

**Why:** `stopped` is normal. After **120 minutes without work**, the server stops to give your memory back. `stale` means that it ended without saying goodbye, for example because the PC was shut down.

**Fix:** start it again. Nothing is lost.

```powershell
python -m paattu server start --wait
```

For a long day with breaks, let it wait 4 hours: `python -m paattu server start --wait --idle-minutes 240`.

## 10. A secret in a screenshot

**You see** an API key or a token in a screenshot, video or chat that you shared. These are secret codes, like passwords. They are in the `.env` file.

**Why it matters:** anyone who sees a key can use your account. Deleting the picture is not enough.

**Fix: rotate the key.** That means: make a new one and delete the old one. Do it today.

1. Gemini: https://aistudio.google.com/apikey
2. Groq: https://console.groq.com/keys
3. Hugging Face: https://huggingface.co/settings/tokens
4. Put the new key in `.env` in PyCharm, and save.
5. Check it. This command never shows the keys themselves:

```powershell
python -m paattu doctor
```

**Next time:** close `.env` before you take a screenshot or share your screen. Never paste it into a chat.
