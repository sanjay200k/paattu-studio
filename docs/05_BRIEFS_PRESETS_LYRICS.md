# Briefs, presets and lyrics

## Briefs

A brief is a YAML file in `briefs\`. YAML rules you need:

- one `key: value` per line;
- text with special characters (`:`, `#`, Tamil letters) is safest in quotes: `"பிரியா"`;
- a list is lines starting with `- `, or `["a", "b", "c"]` on one line;
- `#` starts a comment.

Save the file as **UTF-8** (PyCharm and Notepad on Windows 11 do this by default), or the Tamil letters break.

### Every field

| field | needed? | allowed values | default | meaning |
|---|---|---|---|---|
| `preset` | **always** | a file name in `presets\` without `.yaml` | – | The music style. See the presets below. |
| `recipient_name` | vocal songs | any text | – | The name to sing, in English letters, for example `Priya`. Used in the Tanglish chorus check and in the run folder name. |
| `tamil_name` | optional (recommended) | Tamil script | empty | The same name in Tamil letters, for example `பிரியா`. If given, lyrics QA **requires** it at least twice in each Tamil chorus, and the LLM is told to spell it exactly like this. If empty, paattu guesses Tamil spellings and only **warns** if none is found. |
| `pronunciation` | optional | any text | `recipient_name` | How to say the name, for example `PREE-yaa`. Goes into the lyrics prompt. |
| `occasion` | optional | any text | empty | `25th birthday`, `3rd wedding anniversary`, `YouTube channel intro`... |
| `relationship` | optional | any text | empty | The buyer's relationship to the recipient: `best friend`, `husband`, `channel name`. |
| `memories` | vocal songs | **exactly 3** items | – | Real, concrete details that go into the verses. Blank items are dropped before counting. |
| `mood` | optional | any text | `happy` | `happy`, `romantic`, `energetic`, `calm positive`... Goes into the prompt and the music caption. |
| `language` | optional | `tamil`, `tanglish`, `both` | `tamil` (since v0.2) | Which script the **model sings** (see below). |
| `length` | optional | `intro` (15 s), `short` (60 s), `full` (180 s) | the preset's `default_length` | Song length, and which sections are used. |
| `vocal` | optional | `male`, `female`, `none` | `female` | Singer voice. `none` is not allowed for vocal presets. Instrumental presets always force `none`. |
| `bpm` | optional | a whole number 40–220 | the preset's BPM | Tempo override in beats per minute. `--bpm N` on the command line overrides this again; `--clarity` lowers whichever tempo applies by 10 %. |
| `title` | instrumentals | any text | empty | Song title. Used for the folder name of instrumentals and as the video title. |
| `notes` | optional | any text | empty | Your own notes. Saved, but not used by the program. |

**What `language` does:**

| value | the music model sings | the video shows |
|---|---|---|
| `tamil` | the Tamil-script lyrics | Tamil only |
| `tanglish` | the Tanglish lyrics | Tanglish only |
| `both` | takes alternate: take 1 Tamil script, take 2 Tanglish, take 3 Tamil... | Tamil, with Tanglish underneath |

You always get both lyric files when the LLM writes both. In your real run, the Tamil-script take had 59 % recall and the Tanglish take 36 %, so **`tamil` is the default since v0.2** (in `new-brief` and the example briefs too). `both` still works if you want to compare: look at the `script` column in `scores.csv`.

A run with only Tanglish lyrics works too: it is scored by comparing the Tanglish with the transcript in Latin letters, and its videos show the Tanglish lines.

### Example: a vocal song (your `briefs\example_birthday.yaml`)

```yaml
recipient_name: Priya
tamil_name: "பிரியா"   # name in Tamil script (optional, used by lyrics QA)
pronunciation: "PREE-yaa"
occasion: 25th birthday
relationship: best friend
memories:
  - "college canteen-la sema late night chai"
  - "Kodaikanal trip-la mazhai-la nanainjadhu"
  - "exam munnaadi ellaarukkum notes kuduthadhu"
mood: happy
preset: birthday
language: tamil
length: short
vocal: female
```

### Example: an instrumental (`briefs\example_instrumental.yaml`)

```yaml
title: Temple Morning Reel
occasion: Instagram reel background
mood: calm positive
preset: reel_background
length: short
bpm: 96
```

No name, no memories, no lyrics. The lyrics and whisper stages are skipped.

### Common brief errors

| message | fix |
|---|---|
| `memories must contain exactly 3 items (got 2)` | Add a third memory. |
| `recipient_name is required for vocal songs` | Add `recipient_name`. |
| `preset 'love' has vocals; set vocal to male or female` | Don't use `vocal: none` with a vocal preset. Pick `jingle` or `reel_background` for instrumentals. |
| `unknown preset 'birthdy'. Available: ...` | Spelling. |
| `Input should be 'tamil', 'tanglish' or 'both'` | Spelling of `language`. Same idea for `length` and `vocal`. |
| `Input should be less than or equal to 220` | `bpm` is out of range. |

---

## Presets

A preset is a YAML file in `presets\`. It gives the music its style.

| field | meaning |
|---|---|
| `description` | One line for humans. |
| `style_tags` | Comma-separated words sent to ACE-Step as the "caption" (genre, instruments, feel). The brief's mood and the voice ("clear female tamil vocals, tamil lyrics") are added to it. |
| `bpm` | Default tempo. |
| `structure` | The section order for a **full** song. Allowed names: `intro`, `verse`, `pre-chorus`, `chorus`, `bridge`, `outro`, `inst`. |
| `structures` | Optional: an exact structure per length (`intro` / `short` / `full`). |
| `default_length` | `intro`, `short` or `full`. |
| `instrumental` | `true` = no vocals, no lyrics. |

**How the structure is chosen for a length** (if the preset has no `structures` entry for it):

- `full`: the whole `structure`;
- `short`: `intro` (if the preset has one), then one `verse`, one `chorus`, then `outro` (if it has one). For example, birthday short = `intro, verse, chorus, outro`;
- `intro` (15 s): only `chorus` (instrumentals: `inst`).

`intro` and `inst` sections have no sung lines. They are instrumental parts.

### All 10 presets

| preset | BPM | default length | vocals | style tags (sent to the model) | use it for |
|---|---|---|---|---|---|
| `birthday` | 110 | short | yes | tamil pop, birthday celebration, upbeat, acoustic guitar, tabla, claps, bright, joyful, catchy chorus | Birthday songs for friends and family. |
| `creator_intro` | 120 | intro | yes | tamil pop jingle, catchy hook, energetic, synth, punchy drums, bright, short intro | YouTube / Instagram channel intros. The "name" is the channel name. |
| `family` | 78 | full | yes | tamil melody, emotional, nadaswaram, veena, soft strings, mridangam, warm, nostalgic, heartfelt | Songs for parents, grandparents, family events. |
| `folk_fusion` | 104 | full | yes | tamil folk fusion, urumi melam, acoustic guitar, electronic beat, rural flavour, modern production, uplifting | Village or hometown pride with a modern feel. |
| `jingle` | 116 | intro | **no** | instrumental jingle, tamil, cheerful, nadaswaram lead, claps, bright, commercial, memorable motif, no vocals | Shop or brand jingles, ad music. |
| `kuthu` | 132 | short | yes | tamil kuthu, parai drums, thavil, nadaswaram, energetic, folk dance, festive, heavy bass, call and response | Dance songs, wedding sangeet, college events. |
| `lofi` | 75 | short | yes | lofi hip hop, chill, tamil, veena samples, mellow rhodes, vinyl crackle, soft drums, relaxed | Calm, study, late-night songs. |
| `love` | 82 | full | yes | tamil romantic melody, soft piano, bamboo flute, strings, gentle percussion, warm, intimate, emotional | Anniversaries, proposals, partners. |
| `melody` | 88 | full | yes | tamil melody, soft, carnatic influence, violin, flute, tabla, smooth vocals, soothing | Gentle all-purpose songs, gratitude songs. |
| `reel_background` | 100 | short | **no** | instrumental, tamil fusion, background music, light percussion, veena, flute, positive, loopable, no vocals | Background music for reels and vlogs. |

**Structures:**

| preset | full structure | short | intro (15 s) |
|---|---|---|---|
| birthday, family, folk_fusion, love, melody | intro, verse, chorus, verse, chorus, bridge, chorus, outro | intro, verse, chorus, outro | chorus |
| kuthu | intro, chorus, verse, chorus, verse, chorus, outro | intro, verse, chorus, outro | chorus |
| lofi | intro, verse, chorus, verse, chorus, outro | intro, verse, chorus, outro | chorus |
| creator_intro | intro, chorus, verse, chorus, verse, chorus, outro (from `structures`) | intro, chorus, verse, chorus | chorus |
| jingle | intro, inst, outro | intro, inst, outro | inst |
| reel_background | intro, inst, inst, outro | intro, inst, inst, outro | inst |

**On the GTX 1650, `full` (3 minutes) has not been timed yet.** 30 s and 60 s takes both took about 132 s (17 Dec 2026), but a 3-minute take needs more memory and may trigger the out-of-memory fallbacks (fewer steps, shorter). Consider `length: short`, or the Colab backend, for full songs.

---

## Lyrics writing guide

Whisper and the listener must understand the words. These rules make Tamil singing clearer. They are the same rules the short-song prompt gives the chatbot, and lyrics QA checks most of them.

| rule | why |
|---|---|
| **6 to 9 syllables per line.** Keep lines in one section about the same length. | Long lines are sung fast and words get swallowed. QA warns over 10. |
| **Everyday spoken Tamil.** Write the way friends talk at home (`வாழணும்`, not `வாழ்க வளமுடன்`). | The music model and whisper both know common words better. |
| **English words in Tamil letters** in the Tamil file: `ஹேப்பி பர்த்டே`, `காலேஜ்`. | The model sings them with a Tamil accent. QA does not count them as English. |
| **Name at the start or end of a chorus line**, at least **2 times in every chorus**. Never in the middle of a long line. | The name is the most important word. At a line edge it gets a clear beat. QA needs 2 per chorus. |
| **60 s song = 1 verse + 1 chorus + short outro.** 4 lines in the verse, 4 in the chorus, 2 in the outro. | More sections in 60 s means the model rushes. QA warns about more than 3 lyric sections. |
| **Repeat the chorus exactly**, word for word. | Repetition helps the model and the listener. |
| **No stage directions, emojis or brackets** inside lines. | Everything in a line gets sung. |
| **Tamil and Tanglish files match line by line.** | The video shows both lines together. |

### Good example (60 s birthday, for Priya)

```
[intro]
[verse]
காலேஜ் கேண்டீன் சாயா
கொடைக்கானல் மழை நாள்
எல்லாருக்கும் உன் நோட்ஸ்
மறக்க முடியாது
[chorus]
ஹேப்பி பர்த்டே பிரியா
சிரிச்சுக்கிட்டே வா வா
நூறு வயசு வாழணும்
பிரியா பிரியா வா
[outro]
பிரியா பிரியா வா
ஹேப்பி பர்த்டே பிரியா
```

**Why it is good** (checked with the real lyrics QA: no errors):

- Syllables per line: verse 6, 7, 6, 7; chorus 7, 7, 8, 7; outro 7, 7. All inside 6 to 9, and even.
- The verse uses the three memories from the brief, in short everyday words.
- `ஹேப்பி பர்த்டே`, `காலேஜ்`, `கேண்டீன்`, `நோட்ஸ்` are English words in Tamil letters.
- The name is at the end of chorus line 1 and at the start of line 4: 3 times in the chorus.
- Only verse, chorus and outro, as a 60 s song needs.

### Bad example (do not write like this)

```
[verse]
மலர்கள் மணம் வீசும் இனிய பொன்னாளில் உன் பிறந்தநாள் வாழ்த்துக்கள்
இன்று உன் Birthday நீ எப்போதும் Happy-ஆ இரு
[chorus]
உன் புன்னகை பிரியா என் வாழ்வின் ஒளியே
இந்த நாள் உனக்காக மட்டுமே பூத்தது
[verse]
நண்பர்கள் எல்லாரும் உன்னை வாழ்த்துகிறார்கள்
[bridge]
வானம் போல் உன் மனம் விரிந்து நிற்கட்டும்
```

**Why it is bad** (what the real lyrics QA says):

- **Error:** the name is only once in the chorus, and in the middle of a line.
- Lines are 12 to 21 syllables. The first line (21) cannot be sung clearly in 60 s.
- Literary words (`பொன்னாளில்`, `வாழ்த்துகிறார்கள்`) instead of spoken Tamil.
- `Birthday` and `Happy` in English letters inside the Tamil file.
- 4 lyric sections (verse, chorus, verse, bridge) for a 60 s song: too many.
- No memories from the brief. It could be for anyone.

---

## Writing or fixing lyrics yourself

You can always write or change the lyrics by hand. There are two places:

1. **`response.txt`** in the run folder (manual mode): paste a chatbot reply in any of the formats below. paattu turns it into the two lyrics files.
2. **`lyrics.ta.txt` and `lyrics.tanglish.txt`** directly: edit them, then press `r` at the approval prompt, or run `generate` / `resume`. QA runs again automatically.

### Formats accepted in `response.txt`

Lines that start with `#` are ignored, so leave the example comments in place and paste **below** them. Code fences (```` ``` ````) around the reply are removed too.

**Format 1: JSON** (this is what the prompt asks the chatbot for):

```json
{"title": "Priya Paattu", "name_tamil": "பிரியா",
 "tamil": "[verse]\nகாலை சூரியன் உனக்காக உதிச்சு\n...\n[chorus]\nஹேப்பி பர்த்டே பிரியா, பிரியா\n...",
 "tanglish": "[verse]\nKaalai sooriyan unakkaaga udhichchu\n...\n[chorus]\nHappy birthday Priya, Priya\n..."}
```

`title` and `name_tamil` are optional. `\n` means a new line.

**Format 2: plain text with a separator.** Tamil first, then a line `=== TANGLISH ===` (any number of `=`, any upper/lower case), then the Tanglish. An optional `=== TAMIL ===` line at the top is also fine.

```
[verse]
காலை சூரியன் உனக்காக உதிச்சு
[chorus]
ஹேப்பி பர்த்டே பிரியா, பிரியா
=== TANGLISH ===
[verse]
Kaalai sooriyan unakkaaga udhichchu
[chorus]
Happy birthday Priya, Priya
```

(Older replies with a `TAMIL:` line and a `TANGLISH:` line are also understood.)

**Format 3: only one script.** Just the Tamil lyrics, or just the Tanglish. paattu counts the letters to see which script it is. QA then warns that the other one is missing, and the song is sung in the script you gave.

### Section tags

- Put each tag on **its own line**, in square brackets: `[intro]`, `[verse]`, `[pre-chorus]`, `[chorus]`, `[bridge]`, `[outro]`, `[inst]`.
- `[Verse 1]` and `[CHORUS]` are fixed automatically to `[verse]` and `[chorus]` when lyrics come from a reply. Anything else, such as `[hook]` or `[rap]`, is a QA **error**.
- No text before the first tag (QA error).
- At least one `[chorus]` (QA error otherwise).
- `[intro]` and `[inst]` have no lines. They are instrumental parts.
- Following the preset's structure is best, but different sections are only a warning. If the preset starts with `[intro]` and your lyrics don't, paattu adds an empty `[Intro]` for the model.

### Name rules

- The name must appear **at least twice in every `[chorus]`**, in both scripts.
- Tamil file: QA looks for `tamil_name` from the brief (and the English-letter name). Without `tamil_name`, it looks for the LLM's `name_tamil` and its own guesses (for example `Priya` → `பிரியா`, `ப்ரியா`, ...). A miss is then only a warning.
- Tanglish file: QA looks for `recipient_name` as written in the brief.
- Punctuation doesn't matter: `பிரியா...` and `Priya,` both count.

### Other QA rules

- **English words:** in the Tamil file, at most 15 % of words may be English (Latin letters). The name and the words in `data\english_allowlist.txt` (happy, birthday, love, super, sema, ...) don't count. Writing English in Tamil letters (`ஹேப்பி பர்த்டே`) never counts as English.
- **Banned phrases:** nothing from `data\banned_phrases.txt`.
- **Syllables:** lines in one section should have similar syllable counts (QA warns if the longest and shortest line differ by more than 4, or if the counts vary a lot overall). Tamil syllables are counted as letters ("aksharams"). A consonant with a pulli (க்) counts as half and is not counted. Tanglish syllables are counted as groups of vowels.

- **Long lines:** QA warns about every line over **10 syllables** (in the Tamil file, or the Tanglish file if there is no Tamil). Long lines get rushed and mumbled.
- **Short songs:** for `length: short`, QA warns if there are **more than 3 lyric sections** ("use verse, chorus, outro").

### The short-song prompt

For `length: short` (60 s) the lyrics prompt adds extra rules, because a crowded 60-second song is the main reason words get lost:

- only **1 verse, 1 chorus and a short outro** (the preset's instrumental `[intro]` stays);
- **4 lines** in the verse and the chorus, **2** in the outro;
- **6 to 9 syllables** in every line;
- everyday spoken Tamil, the way friends talk at home;
- English words written in **Tamil letters** in the Tamil version (`ஹேப்பி பர்த்டே`);
- the name at the **start or the end** of chorus lines, never in the middle.

All lengths now ask for 6–9 syllables per line (it was 6–10).

### Tips for clear Tamil singing

- **Short lines:** 6 to 9 syllables, similar within a section.
- **Everyday spoken Tamil**, not literary Tamil. The model and whisper both handle common words better.
- **Repeat the chorus exactly** each time. Repetition helps the model and the listener.
- **Put the name at a strong point**, such as the start or end of a chorus line: `ஹேப்பி பர்த்டே பிரியா, பிரியா`.
- **Write English words in Tamil letters** in the Tamil file (`ஹேப்பி பர்த்டே`), so the model sings them with a Tamil accent and QA doesn't count them as English.
- **Avoid long consonant clusters and rare letters**. They are often swallowed when sung.
- **No stage directions**, emojis or translations in brackets. They get sung.
- **Make both files match line by line.** It is needed for the two-line video subtitles. If the line counts differ, the Tanglish subtitle line is dropped.
- **Still unclear?** Generate with `--clarity` (10 % slower, "clear diction, slow vocal delivery, vocals upfront" in the caption), or set a slower tempo with `--bpm`.

### A full worked example

The brief is `briefs\example_birthday.yaml` (Priya, birthday, short). The short birthday structure is `intro, verse, chorus, outro`.

**1. Start:**

```powershell
python -m paattu lyrics briefs\example_birthday.yaml
```

Notepad opens `prompt.txt` and `response.txt`.

**2.** Copy all of `prompt.txt` into a chatbot. Paste its reply into `response.txt` below the `#` lines. Here is the reply from your real run, `20261216-123731_birthday-priya`, in format 2:

```
[verse]
காலை சூரியன் உனக்காக உதிச்சு
காற்றும் இன்று உன் பெயர் சொல்லுது
சிரிப்பால நீ வீடு நிரப்புவ
உன் நாள் இன்று, கொண்டாடுவோம் வா
[chorus]
ஹேப்பி பர்த்டே பிரியா, பிரியா
நூறாண்டு வாழ்க நீ பிரியா
அன்பும் மகிழ்ச்சியும் உனக்காக
இந்த பாட்டு உனக்கு மட்டும் தான்
[verse]
சின்ன சின்ன கனவுகள் எல்லாம்
பெரிய பெரிய வெற்றியா மாறணும்
கை பிடிச்சு நாங்க இருக்கோம்
என்னைக்கும் உன்னோட நிற்போம்
[chorus]
ஹேப்பி பர்த்டே பிரியா, பிரியா
நூறாண்டு வாழ்க நீ பிரியா
அன்பும் மகிழ்ச்சியும் உனக்காக
இந்த பாட்டு உனக்கு மட்டும் தான்
[outro]
பிரியா... வாழ்க வாழ்க
இந்த நாள் போல் என்னாளும் சந்தோஷம்
=== TANGLISH ===
[verse]
Kaalai sooriyan unakkaaga udhichchu
Kaatrum indru un peyar solludhu
Sirippaala nee veedu nirappuva
Un naal indru, kondaaduvom vaa
[chorus]
Happy birthday Priya, Priya
Nooraandu vaazhga nee Priya
Anbum magizhchiyum unakkaaga
Indha paattu unakku mattum dhaan
[verse]
Chinna chinna kanavugal ellaam
Periya periya vetriyaa maaranum
Kai pidichu naanga irukkom
Ennaikkum unnoda nirpom
[chorus]
Happy birthday Priya, Priya
Nooraandu vaazhga nee Priya
Anbum magizhchiyum unakkaaga
Indha paattu unakku mattum dhaan
[outro]
Priya... vaazhga vaazhga
Indha naal pol ennaalum santhosham
```

Save, and press Enter in PowerShell.

**3. Read the QA result.** This is the real `qa.json` result for these lyrics:

```
  warn  tamil: structure ['verse', 'chorus', 'verse', 'chorus', 'outro'] differs from preset ['intro', 'verse', 'chorus', 'outro'] (an instrumental [intro] will be added at generation)
  warn  tanglish: structure [...] differs from preset [...] (an instrumental [intro] will be added at generation)
  warn  tanglish: [outro] #5 uneven syllables [5, 10] (spread 5); fix:
      ( 5) Priya... vaazhga vaazhga
      (10) Indha naal pol ennaalum santhosham
Lyrics QA passed
```

What each line means:

- **Structure warning:** the chatbot wrote two verses and two choruses, but a *short* birthday song expects one of each. That's allowed, but it makes the 60-second take crowded, which is why since v0.2 QA also says "too many sections for a short song" and the prompt asks for 1 verse + 1 chorus + outro. An `[Intro]` is added for the model.
- **Uneven syllables:** the outro lines have 5 and 10 syllables. They would sing unevenly. A fix: make the first line longer, for example `Priya... vaazhga vaazhga nee` / `பிரியா... வாழ்க வாழ்க நீ`.
- **No errors:** each chorus has "பிரியா" 3 times and "Priya" 3 times. No banned phrases. 0 % English in the Tamil file (`ஹேப்பி பர்த்டே` is in Tamil letters).

**4. Optional fix:** edit `lyrics.ta.txt` and `lyrics.tanglish.txt`, save, and run `generate` (or press `r` at the approval prompt in `make`). QA runs again.

**5. Continue:**

```powershell
python -m paattu generate 123731 --takes 2
```
