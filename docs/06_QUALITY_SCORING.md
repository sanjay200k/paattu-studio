# Quality and scoring

paattu judges songs in two different ways. Keep them apart in your head:

1. **The take score (0–100)** ranks the takes against each other. Higher is better. It is used to sort and to suggest the best take.
2. **The quality bar (PASS/FAIL)** is a fixed set of minimum rules. It tells you whether a song is good enough to deliver.

A take can be the best of the run (highest score) and still FAIL the bar. That is exactly what happened in your run `20261216-123731_birthday-priya`.

All of this lives in `paattu/score.py` (score), `paattu/report.py` (bar) and `paattu/audio.py` (measurements). The numbers are in `paattu/config.py`.

---

## The measurements

### 1. Word recognition (recall)

- **whisper** is a free speech-recognition model from OpenAI. paattu uses **faster-whisper**, a faster version of it. It listens to the take and writes down what it hears, in Tamil script (paattu tells it the language is Tamil).
- paattu takes the words of `lyrics.ta.txt` (without section tags) and checks, for each word, whether whisper wrote down a **similar** word. "Similar" is fuzzy matching: two words count as the same if they are at least 75 % alike (using the RapidFuzz library). Before comparing, both texts are **normalised**: punctuation removed, lower case, invisible joiner characters removed.
- **Recall** = (lyric words found) ÷ (all lyric words). 0.59 means 59 % of the words were heard.
- The lyrics are **not** given to whisper as a hint, on purpose. A hint would make whisper "hear" words that were never sung clearly.
- Whisper's output is saved in `transcripts\<hash>_<whisper size>.json` and reused next time. `<hash>` is the start of the sha1 of the wav file, so a regenerated take (new audio, same file name) always gets a fresh transcript.
- **Tanglish-only runs** (no `lyrics.ta.txt`): the Tanglish words are compared with whisper's Tamil transcript **romanised** to Latin letters. Both sides become simple "phonetic keys" first (`zh`→`l`, `th`/`dh`→`t`, `sh`/`ch`→`s`, double letters made single, ...), so `Kaalai` matches காலை.

Real example from take_01 of your run (start of the transcript):

```
காலை சூர்யின் முன்னுக்காக உதிக்ச்சு, கால் திரும்மின் ரூந்தையில் சொல்லுகிறது ...
```

The lyrics were `காலை சூரியன் உனக்காக உதிச்சு / காற்றும் இன்று உன் பெயர் சொல்லுது`. `காலை` matched exactly, `சூர்யின்` ≈ `சூரியன்` and `உதிக்ச்சு` ≈ `உதிச்சு` matched fuzzily, and `ரூந்தையில்` did not match `பெயர்`. That is how you end up at 59 %.

#### Strict and lenient recall

Singers and whisper often swap letters that sound alike. paattu therefore measures recall twice:

- **strict**: the rule above. The **PASS/FAIL bar uses strict recall.**
- **lenient**: a word also counts if it matches after folding sound-alike letters with this table (`LENIENT_MAP` in `paattu/tamil.py`):

| group | folded to | example |
|---|---|---|
| ள (retroflex l), ழ (zh) | ல | வாழ்க ≈ வால்க |
| ண (retroflex n), ந (dental n) | ன | கண்ணே ≈ கன்னெ |
| ற (trilled r) | ர | நூறு ≈ நூரு |
| long vowels ஆ ஈ ஊ ஏ ஓ | short அ இ உ எ ஒ | ஊர் ≈ உர் |
| long vowel signs ◌ா ◌ீ ◌ூ ◌ே ◌ோ | ◌ா dropped, ◌ீ → ◌ி, ◌ூ → ◌ு, ◌ே → ◌ெ, ◌ோ → ◌ொ | பாட்டு ≈ பட்டு |

A word counts as heard leniently if it matches strictly **or** after folding, so lenient is never lower than strict. **Ranking uses lenient** (it is the `recall` part of the take score). The report shows both, and when strict is below 70 % but lenient is not, it adds "Would pass with lenient matching": the misses are then mostly sound-alike letters, so listen before you throw the take away. In Tanglish-only runs strict and lenient are equal (the phonetic keys already fold these sounds).

On the docs example above, lenient changes nothing: the misses there (`பெயர்` vs `ரூந்தையில்`) are real misses, not sound-alike letters.

### 2. Name check

- Was the name heard? paattu checks whisper's words against `recipient_name`, `tamil_name` and the LLM's `name_tamil` (at least 80 % alike).
- Result: yes or no.

### 3. Loudness (LUFS)

- **LUFS** (Loudness Units relative to Full Scale) measures how loud a song *feels* to people, not just its highest point. It is always a negative number. Closer to 0 = louder.
- YouTube, Spotify and Instagram play music at about **-14 LUFS**. Louder songs are turned down; quieter ones sound weak next to others.
- Measured with the `pyloudnorm` library over the whole file ("integrated" loudness).

### 4. Clipping and true peak

- **Clipping** happens when the audio is louder than the maximum a file can hold. The tops of the waves get cut off, and it sounds crackly or distorted. paattu counts the share of samples at 99.9 % of full scale or more.
- **True peak** (in **dBTP**, decibels true peak) is the real highest point of the sound wave, including peaks *between* the stored samples that appear when the file is played or converted to MP3. Measured by ffmpeg's `ebur128` filter. Below 0 dBTP is needed. -1 dBTP or lower is safe.

### 5. Silence

- ffmpeg's `silencedetect` finds quiet parts (below -50 dB for at least 0.5 s).
- Silence at the very start and end is ignored (mastering cuts it). Only the **longest silence inside** the song counts. A gap of several seconds usually means the model "dropped out".

### 6. Duration

- The take's length compared with the target: 15 s (`intro`), 60 s (`short`) or 180 s (`full`).
- Duration is only used in the score. It is not a PASS/FAIL rule.

---

## The take score (0–100)

Each measurement becomes a sub-score from 0 to 1:

| part | weight | how the 0–1 sub-score is made |
|---|---|---|
| recall | 35 % | The **lenient** recall (take_01 of your run: 0.63). |
| name | 15 % | 1 if the name was heard, else 0. |
| silence | 20 % | 1 if the longest inner silence ≤ 2 s. Then it falls by 0.25 per extra second (6 s or more → 0). |
| clipping | 15 % | 1 if no clipping and true peak ≤ 0 dBTP. 0.5 if the true peak is above 0 or a few samples clip. 0 if 0.1 % or more of the samples clip. |
| duration | 10 % | 1 if the length is exactly the target. It falls to 0 at ±50 % off. |
| loudness | 5 % | 1 at -14 LUFS. It falls to 0 at 6 LU away (-20 or -8). Low weight, because mastering fixes loudness. |

**Total** = 100 × the weighted average. For **instrumentals**, recall and name are dropped and the other weights are scaled up to fill 100 %.

**Your rating beats the auto score.** `python -m paattu listen RUN` plays the top takes (in your normal music player) and asks two 1–5 ratings: **clarity** (can you understand the words?) and **overall** (would you send it?). They are saved in `run.json["ratings"]`. After that, the ranking is: rated takes first, sorted by the average of your two ratings, auto score as the tie-breaker; then unrated takes by auto score. The report and the score table show your rating in the "you" column.

Worked example, take_01 of your run:

```
recall   0.63  × 0.35 = 0.221   (lenient recall; strict is 0.589)
name     1.0   × 0.15 = 0.150
silence  1.0   × 0.20 = 0.200
clipping 1.0   × 0.15 = 0.150
duration 1.0   × 0.10 = 0.100
loudness 0.841 × 0.05 = 0.042   (-14.95 LUFS is 0.95 away from -14 → 1 - 0.95/6 = 0.841)
                       -----
                       0.863  → 86.3
```

---

## The quality bar (PASS/FAIL)

| check | rule | applies to |
|---|---|---|
| intelligibility | recall **≥ 70 %** | vocal songs |
| name | recipient name heard | vocal songs |
| no clipping | true peak **≤ -1.0 dBTP** and almost no clipped samples | final master only |
| loudness | **-14 LUFS ± 1** (between -15 and -13) | final master only |
| no gaps | no silence **longer than 2 s** inside the song | everything |

- **Pre-master** (after `score`): raw takes are judged **without** the clipping and loudness rules, because mastering fixes those.
- **Final** (after `pick`): the mastered `final.wav` is judged on all rules. Recall and name come from the picked take's score.
- **Overall PASS** means no rule failed (rules that don't apply are ignored).
- The result is stored in `run.json["verdict"]` (`stage`, `pass`, `take`, each check, `recall_strict`, `recall_lenient`, `lenient_would_pass`, your `rating`), and per take in `scores.json` (`bar_pass`, `checks`). `runs`, `report` and `pick` read it from there, never from the wording of `report.md`. `runs` shows "FAIL (lenient: pass)" when only strict recall failed.

---

## Reading `scores.csv`

Open it in Excel, or in PyCharm. Your real file (run 123731, scored with v0.2 on 18 Dec 2026):

```
take,total,seed,script,recall,recall_lenient,recall_mode,name_heard,lufs,true_peak,clip_ratio,max_inner_silence,duration,s_loudness,s_clipping,s_silence,s_duration,s_recall,s_name
take_01,86.3,1535865473,tamil,0.589,0.63,tamil,True,-14.9517,-0.9,0.0,0.0,60.0,0.841,1.0,1.0,1.0,0.63,1.0
take_02,77.0,1535865474,tanglish,0.356,0.384,tamil,True,-15.7537,-0.5,0.0,0.0,60.0,0.708,1.0,1.0,1.0,0.384,1.0
```

| column | meaning | take_01 says |
|---|---|---|
| `take` | file name in `takes\` | take_01.wav |
| `total` | score 0–100 (rows are sorted by it) | 86.3, the best |
| `seed` | the random seed. Use `--seed` to make it again | 1535865473 |
| `script` | which lyrics were sung: `tamil`, `tanglish` or `none` | Tamil script |
| `recall` | strict share of lyric words whisper found (0–1); used by the bar | 0.589 = 59 %, **below 0.70** |
| `recall_lenient` | the same with sound-alike letters folded; used for ranking (and for `s_recall`) | 0.63 = 63 % |
| `recall_mode` | `tamil` (Tamil script compared) or `latin` (Tanglish-only run, romanised) | tamil |
| `name_heard` | name recognised | True |
| `lufs` | raw loudness | -14.95 (mastering will set -14) |
| `true_peak` | raw true peak, dBTP | -0.9 (mastering will set -1.5) |
| `clip_ratio` | share of clipped samples | 0.0, clean |
| `max_inner_silence` | longest silence inside, seconds | 0.0, no gaps |
| `duration` | seconds | 60.0, exactly on target |
| `s_*` | the 0–1 sub-scores from the table above | |

**Reading it:** take_01 (Tamil script) is clearly better than take_02 (Tanglish): 59 % vs 36 % strict recall (63 % vs 38 % lenient). For this song, ACE-Step pronounced the Tamil-script lyrics better. Both FAIL pre-master only because of recall.

## Reading `report.md`

Your real report (run 123731, made by v0.2 on 18 Dec 2026), with notes after `<-`.

- **you** is your `listen` rating, for example `4.5 (c5/o4)` (clarity 5, overall 4). `-` means not rated yet.
- **recall strict** decides PASS/FAIL. **recall lenient** forgives sound-alike letters and is used for ranking.
- When strict recall fails but lenient would pass, a line *"Would pass with lenient matching (75% lenient vs 60% strict)"* follows the status. Here lenient (63 %) is also below 70 %, so the line is not shown.

```markdown
# Run report: 20261216-123731_birthday-priya

- Generated: 2026-12-18 10:18
- Preset: **birthday** | length: short (60 s) | vocal: female | bpm: 110     <- from brief.yaml
- For: **Priya** (25th birthday, best friend)
- Backend: local | model: acestep-v15-turbo | base seed: 1535865473        <- from job.json

## Generation                                                              <- from takes\meta.json

- GPU: NVIDIA GeForce GTX 1650 (4.3 GB) | VRAM peak 3.7 GB | total 24.0 min
- take_01: acestep-v15-turbo, 8 steps, 60 s, 629 s to generate, VRAM peak 3.5 GB
- take_02: acestep-v15-turbo, 8 steps, 60 s, 383 s to generate, VRAM peak 3.7 GB
                                                                           <- an "OOM fallback: ..." line would appear here if memory ran out

## Takes (ranked)

| take | you | total | seed | script | recall strict | recall lenient | name | LUFS | TP dBTP | max silence s | dur s | bar (pre-master) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| take_01 | - | 86.3 | 1535865473 | tamil | 59% | 63% | yes | -15.0 | -0.9 | 0.0 | 60.0 | FAIL |   <- FAIL: strict recall < 70 %
| take_02 | - | 77.0 | 1535865474 | tanglish | 36% | 38% | yes | -15.8 | -0.5 | 0.0 | 60.0 | FAIL |

_Pre-master bar ignores loudness/peak (fixed in post). The bar uses strict recall; lenient recall forgives sound-alike letters (ள/ழ/ல, ண/ந/ன, ற/ர, long/short vowels) and is used for ranking. "you" = your rating from `python -m paattu listen` (rated takes rank first)._

## Status: best take take_01 is **FAIL** (pre-master). Run `python -m paattu pick 20261216-123731_birthday-priya <N>` to master.
```

After `pick`, the "Status" line is replaced by a **Final master** table and the overall verdict. This is the real end of the report of run 114311 (a short test song that passed):

```markdown
## Final master (take_01)

| check | value | result |
|---|---|---|
| lyric words recognised >= 70% | 100% | PASS |
| recipient name heard | yes | PASS |
| no clipping (true peak <= -1.0 dBTP) | -12.50 dBTP | PASS |
| loudness -14 +-1 LUFS | -13.87 LUFS | PASS |
| no silence > 2 s inside | 0.00 s | PASS |

## Overall: **PASS**

Files in `final/`: final.mp3, final.wav, lyrics.ta.txt, lyrics.tanglish.txt, lyrics_16x9.ass, lyrics_9x16.ass, preview.mp3, video_16x9.mp4, video_9x16.mp4
```

If you approved lyrics despite QA errors, the report also has a line **"QA overridden by user"** with the errors listed.

---

## What to do when a check fails

### Recall below 70 %

This is the most common failure, and the hardest.

1. **Listen first.** Whisper is not great at sung Tamil. If the words sound clear to you and a Tamil speaker, the song may be fine to deliver. The bar is a guide, not a law. Mention it to yourself in your notes.
2. **Look at lenient recall.** If the report says "Would pass with lenient matching", the misses are mostly sound-alike letters (ள/ழ/ல, ண/ந/ன, ற/ர, long/short vowels). Listen with `python -m paattu listen 123731`.
3. **Compare scripts.** With `language: both`, look at the `script` column. If Tamil wins (as in your run), use `language: tamil`, which is the default since v0.2.
4. **Make more takes with new seeds:** `python -m paattu generate 123731 --takes 2`. The old takes, transcripts and scores are moved to `RUN\archive\<time>\` first (use `--replace` to delete them instead).
5. **Simplify the lyrics:** shorter lines (6–9 syllables), common words, an exact repeated chorus. A 60-second song with two verses and two choruses (like your run) is crowded. Since v0.2 a short song is asked for as 1 verse + 1 chorus + a short outro, and QA warns about extra sections and lines over 10 syllables.
6. **Slow down:** `--clarity` makes the song 10 % slower and adds "clear diction, slow vocal delivery, vocals upfront" to the caption. Or set the tempo yourself with `--bpm 100`.
7. **Try the XL model** (better pronunciation) on Colab or the HF Space.
8. **Check the vocals alone:** install demucs and use `pick --stems`. A busy mix also hurts whisper.

### Name not heard

- Put the name at the start or end of chorus lines, and repeat it.
- Use the spelling people actually say (`pronunciation` in the brief helps the LLM).
- Give `tamil_name` in the brief, so whisper's Tamil spelling can match it.
- For unusual names, make more takes. Some seeds pronounce names better.

### Clipping / true peak too high (final)

- Rare, because mastering limits the peak to -1.5 dBTP. If it happens, the raw take was badly distorted. Pick another take.

### Loudness off (final)

- Mastering aims at -14 LUFS and does a second pass if the first is off by more than 0.5. If it still fails, the take is probably mostly silence or extremely dynamic. Pick another take.

### Silence longer than 2 s inside

- The model left a gap. This can't be fixed in mastering. Pick another take, or generate more.
- Instrumental intros sometimes contain quiet passages. Listen to decide.

### Duration far from target

- Not a PASS/FAIL rule. Out-of-memory fallbacks can make takes shorter (×0.75). Check `report.md` for "OOM fallback: duration ..." lines. Close other apps and regenerate if you need the full length.
