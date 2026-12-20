# How paattu-studio works (the big picture)

Read this page first. It explains the whole program in plain words. You don't need to know any code.

The examples are your own songs. **115951** is your Tamil song for Divya. **220007** is your English song for Dilshani. The number is the **run id**: the time you started the song (11:59:51 and 22:00:07).

## What goes in, what comes out

**You put in two things:**

1. **A brief.** This is a small text file that describes the song: the name, the occasion, three memories, and the music style.
2. **The lyrics.** These are the words of the song. You get them from a chatbot (such as Gemini or ChatGPT) or write them yourself. Then you paste them into a file.

**You get these files out:**

| file | what it is |
|---|---|
| `final.mp3` | The finished song. |
| `preview.mp3` | A 20-second sample with beeps. You send it before the customer pays. |
| `video_9x16.mp4` | A tall video with the lyrics, for Reels, Shorts and WhatsApp status. |
| `video_16x9.mp4` | A wide video with the lyrics, for YouTube and TV. |
| `deliver\` | A folder with copies of the files to send, plus two ready WhatsApp messages. |

## The whole path in one picture

```mermaid
flowchart TD
    A[1. Brief<br/>you describe the song] --> B[2. Lyrics<br/>you paste them into response.txt]
    B --> C[3. QA<br/>paattu checks the lyrics, you type y]
    C --> D[4. Generate<br/>the AI model sings 2 takes]
    S[(Server<br/>keeps the AI model loaded)] --- D
    D --> E[5. Score<br/>whisper listens and gives points]
    E --> F[6. Listen and rate<br/>your ears decide]
    F --> G[7. Pick<br/>final.mp3, preview.mp3, 2 videos]
    G --> H[8. Deliver<br/>the folder to send]
```

You do steps 1, 2, 6 and the choosing. The computer does the rest.

## Each step in one sentence

| step | what happens |
|---|---|
| 1. **Brief** | You answer questions (`new-brief`), and paattu saves your answers in the `briefs\` folder. |
| 2. **Lyrics** | paattu writes a request for a chatbot (`prompt.txt`), and you paste the chatbot's answer into `response.txt`. This is called "manual paste". |
| 3. **QA** | paattu checks the lyrics for mistakes ("QA" means quality check), then asks you to type `y` for yes. |
| 4. **Generate** | The AI music model makes the song two times. Each version is called a **take**, and each one sounds different. |
| 5. **Score** | **whisper**, a program that turns singing into text, listens to each take, and paattu gives it 0 to 100 points. |
| 6. **Listen and rate** | You play the takes and give each one 1 to 5 for clarity and overall. |
| 7. **Pick** | You choose one take. paattu **masters** it (cuts silence, sets the right loudness), then makes the preview and the two videos. |
| 8. **Deliver** | paattu copies the files to send into one folder and writes the two messages. |

The command `make` does steps 2 to 7 in one go and stops to ask you when it needs you. `deliver` is a separate command, because you should listen first.

## Two Python environments, and why

paattu is written in **Python**, a programming language. A Python **environment** (also called a **venv**) is a private box of add-on packages for one program.

This project has two boxes:

| box | what is inside | who uses it |
|---|---|---|
| `.venv` | Small packages for paattu itself (about 650 MB). | **You.** Your prompt shows `(.venv)` when it is on. |
| `acestep-venv` | The AI music model's big packages (about 6 GB). | Only paattu. It starts this one by itself. |

**Why two?** Both programs need some of the same packages, but in different versions. In one box they would break each other. In two boxes they can't.

**What you need to remember:** turn on `.venv`. Never touch `acestep-venv`.

## The server: why the first wait is long

The AI music model is called **ACE-Step**. It is about 10 GB big. Loading it from the disk takes about **7 minutes**.

The **server** is a helper that runs in the background on your own PC. It loads the model once and keeps it ready. Nothing goes to the internet.

| what | time on your PC |
|---|---|
| Load the model (once) | about 7 minutes |
| One 60-second take after that | usually 1 to 5 minutes |
| Scoring two takes | about 6 minutes |

Real numbers: song 115951 needed 292 and 137 seconds for its two takes. Song 220007 needed 72 and 448 seconds. The same work can be fast or slow, because it depends on how much memory is free.

**Memory (RAM)** is the space your PC uses for programs that are open. Your PC has 16 GB. The server uses about **10 GB** of it. So:

- Close the browser and other big apps before you make a song.
- Stop the server at the end of the day: `python -m paattu server stop`.
- If you forget, it stops by itself after 120 minutes without work.

## Where every file is

Each song gets its own **run folder** inside `runs\`. This is the real folder of your English song:

```text
runs\20261219-220007_melody-dilshani\
├── brief.source.yaml       your brief, copied exactly as you wrote it
├── brief.yaml              the same brief, with empty fields filled in
├── prompt.txt              the request for the chatbot
├── response.txt            where you paste the lyrics
├── lyrics.tanglish.txt     the clean lyrics that paattu took from response.txt
├── lyrics.json             the song title, if the chatbot gave one
├── qa.json                 the result of the lyrics check
├── job.json                every setting sent to the AI model
├── local_generate.log      the diary of the AI model; read it if something fails
├── takes\
│   ├── take_01.wav         version 1, raw (you picked this one)
│   ├── take_02.wav         version 2, raw
│   └── meta.json           how long each take needed
├── transcripts\            what whisper heard, one file for each take
├── scores.csv              the points, as a table for Excel
├── scores.json             the same points, with more details
├── report.md               the result to read: PASS or FAIL
├── run.json                which steps are done
├── lyric_timing.json       when each line shows in the video
└── final\
    ├── final.mp3           THE SONG
    ├── final.wav           the song in studio quality (a big file)
    ├── preview.mp3         20-second sample with beeps
    ├── video_9x16.mp4      tall video
    ├── video_16x9.mp4      wide video
    ├── lyrics.tanglish.txt a copy of the lyrics
    ├── lyrics_9x16.ass     the video text for the tall video
    └── lyrics_16x9.ass     the video text for the wide video
```

- A **Tamil** song has `lyrics.ta.txt` in place of (or next to) `lyrics.tanglish.txt`.
- The `deliver\` folder is not here yet, because `deliver` was not run for this song. 115951 has one.
- `final\` appears only after the **pick** step.

More details: [Folders and files](02_FOLDERS_AND_FILES.md).

## What the score means, and why FAIL can be a good song

There are two results. Don't mix them up:

- **The score (0 to 100)** sorts the takes. The highest one is suggested first.
- **PASS or FAIL** is a list of fixed rules. One broken rule is enough for FAIL.

The hardest rule is **recall**: whisper must hear at least 70 % of the lyric words. But whisper learned mostly from people *talking*. Singing with music is much harder for it.

| song | score | words heard | result | why |
|---|---|---|---|---|
| 115951, Tamil | 86.5 | 62 % | FAIL | whisper missed most of the first lines, but the song sounds good, and the files to send were made |
| 220007, English | 49.8 | 0 % | FAIL | whisper always listens for **Tamil**, so it can't write down English words |

In both songs, the sound checks passed: loudness, no crackling, no long silence.

**So your ears decide.** A FAIL on the words means "listen carefully". It does not mean "throw it away". But if a *sound* check fails (loudness, clipping, silence), or the name sounds wrong to you, pick another take. More: [FAIL but sounds good](06_QUALITY_SCORING.md#fail-but-sounds-good).

## Where to go next

- Make a song now: [Step-by-step recipes](recipes.md).
- Something went wrong: [Beginner mistakes](beginner_mistakes.md).
- You see a word you don't know: [Glossary](09_GLOSSARY.md).
