# Briefs, presets and lyrics

## Briefs

A brief is a YAML file in `briefs\`. YAML rules you need:

- one `key: value` per line;
- text with special characters (`:`, `#`, Tamil letters) is safest in quotes: `"பிரியா"`;
- a list is lines starting with `- `, or `["a", "b", "c"]` on one line;
- `#` starts a comment.

Save the file as **UTF-8** (PyCharm and Notepad on Windows 10 and 11 do this by default), or the Tamil letters break.

**A brief is a file, not a command.** Write or edit it in PyCharm (or let `new-brief` write it). Never paste YAML into the terminal: PowerShell tries to run each line as a command and prints errors such as `The term 'recipient_name:' is not recognized as the name of a cmdlet`. The only safe way is the here-string block in [recipe C](recipes.md#c-make-an-english-song).

### Every field

| field | needed? | allowed values | default | meaning |
|---|---|---|---|---|
| `preset` | **always** | a file name in `presets\` without `.yaml` | – | The music style. See the presets below. |
| `recipient_name` | vocal songs | any text | – | The name to sing, in English letters, for example `Priya`. Used in the Tanglish chorus check and in the run folder name. |
| `tamil_name` | optional (recommended) | Tamil script | empty | The same name in Tamil letters, for example `பிரியா`. If given, lyrics QA **requires** it at least twice in each Tamil chorus, and the LLM is told to spell it exactly like this. If empty, paattu guesses Tamil spellings and only **warns** if none is found. Since v0.2.1, `new-brief` shows its guesses when you leave this blank (Divya → `திவ்யா`) and saves the one you accept. |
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

You always get both lyric files when the LLM writes both. In run 123731 (before v0.2), the Tamil-script take had 59 % recall and the Tanglish take 36 %, so **`tamil` is the default since v0.2** (in `new-brief` and the example briefs too). `both` still works if you want to compare: look at the `script` column in `scores.csv`.

A run with only Tanglish lyrics works too: it is scored by comparing the Tanglish with the transcript in Latin letters, and its videos show the Tanglish lines.

### English lyrics

There is no `language: english` yet. For English lyrics, use `language: tanglish`: it means "sing the lyrics in English letters". This is your real brief `briefs\melody-dilshani.yaml` (run 220007):

```yaml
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
```

- The `melody` preset normally has 88 bpm. This brief sets 105, so the song is faster.
- Don't send `prompt.txt` to the chatbot as it is. It asks for Tamil and Tanglish.
- The check (QA) works for English letters: section tags, the name twice in the chorus, banned phrases, long lines. Run 220007 passed with two harmless warnings.
- The score, the preview start and the subtitle times do **not** work for English. Steps and limits: [recipe C](recipes.md#c-make-an-english-song).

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

Lines that start with `#` are ignored, so leave the example comments in place and paste **below** them, on a new line. If `[intro]` sticks to the last comment line (`#[intro]`, as in run 220007), it is ignored too. That is harmless: paattu adds the intro by itself. Code fences (```` ``` ````) around the reply are removed too.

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

This is your first real v0.2 song: run `20261218-115951_birthday-divya` (18 Dec 2026). It sounds good by ear.

**1. The brief** (`briefs\birthday-divya.yaml`, made with `new-brief`):

```yaml
recipient_name: Divya
tamil_name: ''              # blank in this run; v0.2.1's new-brief would fill திவ்யா
pronunciation: DIV-yaa
occasion: 30th birthday
relationship: sister
memories:
- Madurai-la cycle ride
- first salary treat
- terrace-la late night pechu
mood: happy
preset: birthday
language: tamil
length: short
vocal: female
```

**2. Start:**

```powershell
python -m paattu make briefs\birthday-divya.yaml --takes 2 --clarity
```

paattu shows the run id `115951` in big digits and opens this run's `prompt.txt` and `response.txt`. The prompt asks for the short-song structure: `[intro]` (no lines), `[verse]` 4 lines, `[chorus]` 4 lines, `[outro]` 2 lines.

**3.** Copy all of `prompt.txt` into a chatbot. Paste **only its reply** into `response.txt`, below the `#` lines. In this run only the Tamil lyrics were pasted (format 3):

```
[intro]
[verse]
சைக்கிள் ஓட்டின மதுரை தெரு
முதல் சம்பள ட்ரீட் நினைவு
மாடியில பேசின ராத்திரி
எல்லாமே இனிக்குது இன்னும்
[chorus]
திவ்யா ஹேப்பி பர்த்டே திவ்யா
சிரிச்சுக்கிட்டே வாழு திவ்யா
அக்கா தங்கை அன்பு இது
இந்த பாட்டு உனக்கு திவ்யா
[outro]
திவ்யா நீ வாழ்க நூறாண்டு
எங்க வீட்டு சந்தோஷம் நீ
```

Save with Ctrl+S, and press the Enter key in the terminal.

**4. Read the QA result.** This is the real result for these lyrics:

```
Lyrics written by manual: lyrics.ta.txt
  warn  tanglish: empty (generation uses the other script)
Lyrics QA passed
```

What it means:

- **No errors.** The structure is exactly intro, verse, chorus, outro. The chorus has "திவ்யா" 4 times: at the start of line 1 and the end of lines 1, 2 and 4. QA found it with its own spelling guesses, because `tamil_name` was blank.
- **The only warning:** there is no Tanglish file. That is fine for `language: tamil`. The song is sung from the Tamil script, and the video shows Tamil only.
- **Syllables** (from `qa.json`): verse 10, 9, 10, 9; chorus 8, 9, 8, 9; outro 8, 8. Even within each section, and none over 10, so no warning. But verse lines 1 and 3 have 10, one more than the 6 to 9 the prompt asks for.
- **0 % English:** `ஹேப்பி பர்த்டே` and `ட்ரீட்` are English words in Tamil letters.
- **Personal:** the three memories became the verse (`சைக்கிள் ஓட்டின மதுரை தெரு`, `முதல் சம்பள ட்ரீட்`, `மாடியில பேசின ராத்திரி`), in spoken Tamil (`மாடியில`, `சிரிச்சுக்கிட்டே`).

**5. Approve** with `y`. The rest runs by itself: 2 takes at 99 bpm (`--clarity`: 110 → 99), then scoring.

**6. What came out:** take_01 62 % strict recall, take_02 49 %, name heard in both. Whisper missed 14 of the 37 words in take_01, and 10 of those 14 are in verse lines 1 to 3, the two 10-syllable lines among them. Whisper's transcript of the whole take starts only at 26 s. The chorus came through almost completely. Only `ஹேப்பி பர்த்டே` was heard as `எப்பி பற்று` (English words are the hardest). See [FAIL but sounds good](06_QUALITY_SCORING.md#fail-but-sounds-good).

**Lessons for the next lyrics:**

- Keep verse lines at 8 or 9 syllables. The chorus lines (8 and 9) came through best.
- The name at the line edges worked: it was heard in both takes.
- Write a `tamil_name` in the brief (or accept the `new-brief` guess), so QA checks the exact spelling.

**Before v0.2** (run `20261216-123731_birthday-priya`), the chatbot wrote two verses and two choruses for a 60-second song, in both scripts. QA warned "structure differs from preset" and "uneven syllables [5, 10]". The best take had 59 % strict recall. The short-song rules in the prompt now prevent that crowded structure.

**What to keep from this example:** one verse of 4 lines, one chorus of 4 lines with the name at least twice, and a 2-line outro. Short lines with few words give the singer room to say every word clearly, and give whisper (and the customer) a better chance to hear them.
