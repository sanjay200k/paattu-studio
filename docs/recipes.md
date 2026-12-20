# Step-by-step recipes

Each recipe is ready to copy. Type or paste the lines in **PyCharm's Terminal tab**. The **terminal** is the window where you type commands.

Three things to know first:

- **"Press Enter" means the Enter key.** Never type the word.
- **`115951` and `220007` are run ids.** Use your own run id in their place. `python -m paattu runs` lists them all.
- **Paste one command at a time**, and wait until the prompt `(.venv) PS F:\...>` comes back.

| recipe | use it when |
|---|---|
| [A. First time each day](#a-first-time-each-day) | You sit down to work. |
| [B. Make a Tamil song](#b-make-a-tamil-song) | The normal order. |
| [C. Make an English song](#c-make-an-english-song) | The lyrics are in English. |
| [D. Finish a stopped run](#d-finish-a-stopped-run) | Something stopped, or there is no `final\` folder. |
| [E. Find and play the files](#e-find-and-play-the-files) | You want to hear or see the result. |
| [F. Get an MP3 of a raw take](#f-get-an-mp3-of-a-raw-take) | You want to share a take quickly. |
| [G. Deliver to a customer](#g-deliver-to-a-customer) | The song is ready to send. |
| [H. End of the day](#h-end-of-the-day) | You are done. |

## A. First time each day

1. Open PyCharm with the project. Open the terminal: **View > Tool Windows > Terminal** (or Alt+F12).
2. Close the browser and other big apps. The music model needs about 10 GB of memory.
3. Run these lines, one at a time:

```powershell
cd "F:\AI automation\paattu-studio\Main_content"
.venv\Scripts\Activate.ps1
chcp 65001
python -m paattu server start --wait
```

| line | what it does |
|---|---|
| `cd ...` | Goes to the project folder. |
| `Activate.ps1` | Turns on paattu's Python environment. The prompt now starts with `(.venv)`. |
| `chcp 65001` | Makes Tamil letters show correctly. |
| `server start --wait` | Loads the music model and waits until it is ready: about 7 minutes. |

When you see `Server started.`, you can make songs.

## B. Make a Tamil song

**Step 1. Answer the questions.**

```powershell
python -m paattu new-brief
```

These are the answers for your real song 115951:

| question | what to type | meaning |
|---|---|---|
| Preset | press Enter | the music style; `birthday` is the default |
| Recipient name | `Divya` | the name to sing |
| Name in Tamil script | press Enter | paattu then shows its guesses |
| Use guess 1? | press Enter | takes guess 1, `திவ்யா`; or type 2 or 3 |
| Pronunciation hint | `DIV-yaa` | how to say the name |
| Occasion | `30th birthday` | what the song is for |
| Relationship | `sister` | who the person is to the buyer |
| Memory 1 | `Madurai-la cycle ride` | a real memory |
| Memory 2 | `first salary treat` | a real memory |
| Memory 3 | `terrace-la late night pechu` | a real memory |
| Mood | press Enter | `happy` |
| Language | press Enter | `tamil` |
| Vocal | press Enter | `female` voice |
| Length | press Enter | `short` = 60 seconds |
| BPM override | press Enter | the speed of the style; BPM = beats per minute |

At the end it prints `Saved ...\briefs\birthday-divya.yaml`.

**Step 2. Start the song.**

```powershell
python -m paattu make briefs\birthday-divya.yaml --takes 2 --clarity
```

`--takes 2` makes two versions. `--clarity` makes the song 10 % slower and asks for clearer words.

**Step 3. Paste the lyrics.** paattu shows the run id in big digits and opens two files in Notepad (or your default text editor):

1. In `prompt.txt`: press Ctrl+A, then Ctrl+C (select all, copy).
2. Paste it into a free chatbot and send it.
3. Copy **only the chatbot's answer**.
4. In `response.txt`: paste it at the very end, on a **new line** below the lines that start with `#`. Save with Ctrl+S.
5. Click in the terminal and press the Enter key.

**Step 4. Approve.** paattu prints the lyrics and the check. Read them. Type `y` and press Enter. If you want to change a word, edit `lyrics.ta.txt` in the run folder, save, and type `r` to check again.

**Step 5. Wait.** Two takes need about 3 to 10 minutes. Scoring needs about 6 more.

**Step 6. Rate.** Press Enter at "Listen to the top takes and rate them now?". Each take opens in your music player. Listen, then **click back in the terminal** and type a number from 1 to 5 for `clarity` and for `overall`.

**Step 7. Pick.** Press Enter to take the best one, or type another take number. paattu makes the song, the preview and the videos (about 1 minute). It may say FAIL. That is often fine: [listen first](big_picture.md#what-the-score-means-and-why-fail-can-be-a-good-song).

## C. Make an English song

**Read this first.** paattu is built for Tamil. English works today, but with limits. This is what happened with your song 220007:

| what to expect | why |
|---|---|
| The result says **FAIL**, with 0 % of the words heard | whisper is told to listen for Tamil |
| The singer may have a **Tamil accent** | paattu always asks the model for "tamil vocals, tamil lyrics" |
| The preview does **not start at the chorus** | no words were matched, so it starts a quarter of the way in |
| The video lines are **spread evenly**, not in time with the singing | the same reason |

So the score can't help you here. **Only your ears can judge an English song.** A real fix is planned but not built ([Roadmap](11_ROADMAP.md#english-songs)).

**Step 1. Write the brief file.** Copy this **whole block**, from `$text` to the last line, and paste it into the terminal. Change the words for your own song first (do that in Notepad).

```powershell
$text = @'
recipient_name: Dilshani
pronunciation: dil-SHA-nee
occasion: friendship dedication
relationship: friend
memories:
  - Sri Lankan island girl
  - always smiling
  - best friend
mood: happy
preset: melody
language: tanglish
length: short
vocal: female
bpm: 105
'@
[IO.File]::WriteAllText("$PWD\briefs\melody-dilshani.yaml", $text)
```

- The part between `@'` and `'@` is a **here-string**: PowerShell keeps it as text and does not run it. This is the only safe way to paste a brief into the terminal. The closing `'@` must be at the very start of its line.
- The last line saves the text as a file. Change the file name too. A file with the same name is replaced.
- `language: tanglish` means "English letters". There is no `english` choice yet.
- `memories` needs exactly three lines.

**Step 2. Start the song, without `--clarity`:**

```powershell
python -m paattu make briefs\melody-dilshani.yaml --takes 2
```

**Step 3. Get English lyrics.** Don't send `prompt.txt` as it is: it asks the chatbot for Tamil. Write the lyrics yourself, or send the chatbot this text:

```text
Write original English song lyrics for my friend Dilshani.
Memories: Sri Lankan island girl, always smiling, best friend.
Use exactly these tags, each on its own line: [verse] [chorus] [outro]
4 lines in the verse, 4 in the chorus, 2 in the outro.
6 to 9 syllables per line. Use the name at least 2 times in the chorus.
Give me only the tags and the lyrics. No other text.
```

**Step 4.** Paste the lyrics into `response.txt`, on a new line below the `#` lines. Save with Ctrl+S, and press the Enter key in the terminal. These are the real lyrics of 220007:

```text
[verse]
Island girl with a sunny smile
Your laugh can light a mile
Sri Lanka sun is in your eyes
Every day is a sweet surprise
[chorus]
Dilshani, you shine so bright
Friends like you make the world feel right
Sing it loud, Dilshani
This one's for you, Dilshani
[outro]
Dilshani, stay happy, stay free
Thank you for being a friend to me
```

You will see two yellow `warn` lines: `tamil: empty`, and one about the missing `[intro]`. Both are fine. paattu adds the intro by itself.

**Step 5.** Type `y`, wait, listen to **both** takes, and pick the one you like. Ignore the score. Watch the video once before you send it, because the lines are not in time with the singing.

## D. Finish a stopped run

Find the run id first:

```powershell
python -m paattu runs
```

**Which command?** Look at the `stage` column:

| stage says | meaning | do this |
|---|---|---|
| `created`, `lyrics`, `approved` or `generate` | It stopped early. | `python -m paattu resume 220007` |
| `score` | The takes are ready, but nothing was picked, so there is **no `final\` folder**. | `python -m paattu pick 220007 1` |
| `pick` | The song is finished. | Go to [recipe E](#e-find-and-play-the-files). |

- `resume` carries on from the last finished step. Nothing is made twice.
- If `resume` must still make the takes, add the options again, for example `--takes 2 --clarity`. Without them you get 4 takes at normal speed.
- In `pick 220007 1`, the `1` is the take number. Use `2` for `take_02.wav`. You can pick again later with another number.

Your song 220007 is a real example: it was scored in the evening, and `pick 220007 1` made the final files the next morning.

## E. Find and play the files

Run these from the project folder. Change the folder name to your run.

```powershell
start "runs\20261219-220007_melody-dilshani\final\final.mp3"
start "runs\20261219-220007_melody-dilshani\final\preview.mp3"
start "runs\20261219-220007_melody-dilshani\final\video_9x16.mp4"
start "runs\20261219-220007_melody-dilshani\final\video_16x9.mp4"
explorer "runs\20261219-220007_melody-dilshani\final"
```

`start` opens a file in its normal program. `explorer` opens the folder.

**Open the newest finished song**, without typing its name:

```powershell
explorer (Get-ChildItem runs\*\final\final.mp3 | Sort-Object LastWriteTime | Select-Object -Last 1).Directory.FullName
```

## F. Get an MP3 of a raw take

A **raw take** is a version straight from the AI model, before any polishing. It is a big `.wav` file. **ffmpeg** is a free program that converts sound and video files. This makes a small MP3 from take 1:

```powershell
ffmpeg -i "runs\20261219-220007_melody-dilshani\takes\take_01.wav" -b:a 320k "dilshani_take_01.mp3"
```

The new file is in the project folder. Open it with `start "dilshani_take_01.mp3"`. Delete it when you don't need it.

| | raw take as MP3 | `final.mp3` |
|---|---|---|
| made by | this ffmpeg line, in seconds | `pick` |
| loudness | as the model made it; can be too loud or too quiet | set to the level YouTube and Spotify use |
| start and end | as the model made it | silence cut, smooth fade at the end |
| use it for | a quick listen on your phone | **the customer** |

Never send a raw take to a customer. Send `final.mp3`.

## G. Deliver to a customer

**Step 1.** Listen to the whole song and watch one video. Does the name sound right?

**Step 2.** Make the folder to send, and open it:

```powershell
python -m paattu deliver 115951
explorer "runs\20261218-115951_birthday-divya\deliver"
```

**Step 3.** Send the files in this order:

| when | send these files | with the text from |
|---|---|---|
| **Before** payment | only `preview.mp3` | `preview_message.txt` |
| **After** the money has arrived | `final.mp3`, `video_9x16.mp4`, `video_16x9.mp4` and the lyrics file | `whatsapp_message.txt` |

Open each message file, copy the text, and paste it into WhatsApp. `whatsapp_message.txt` includes the licence line: the customer may use the song personally and on their own channel, but may not resell it.

- The messages are always in **Tanglish**. For a customer who doesn't speak Tamil, write your own message in English. Keep the licence line.
- For an English song, `deliver` also prints `missing: lyrics.ta.txt`. Ignore it. There are no Tamil lyrics, and `lyrics.tanglish.txt` (your English text) is in the folder.
- Did you pick another take? Run `deliver` again. It makes the folder new, so **changes you made to the messages are lost**.

## H. End of the day

```powershell
python -m paattu server stop
```

This gives about 10 GB of memory back to your PC. Your songs are safe in `runs\`.
