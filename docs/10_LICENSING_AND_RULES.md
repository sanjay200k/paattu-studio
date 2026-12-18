# Licensing and rules

**Important:** this page explains the rules this project follows and why. It is not legal advice. Licences and terms of service change. Before you start selling at scale, read the current licence pages yourself, and if money or a brand is at stake, ask a lawyer.

## The short version

| you may | you may not |
|---|---|
| Sell songs made with ACE-Step 1.5 through this pipeline. | Use Suno free-tier songs commercially. |
| Use whisper, demucs, ffmpeg and the Noto font as part of making them. | Use Meta MusicGen weights for anything you sell. |
| Write lyrics with an LLM, then check and edit them. | Copy or imitate film songs, tunes or famous lyric lines. |
| Use the customer's own memories and names. | Clone or imitate a real singer's voice, or name real singers, composers or films in briefs and style tags. |

## What you can sell, and why

### ACE-Step 1.5: MIT licence

**Verified per component on 2026-12-17.** Sources: the files on your PC, plus the Hugging Face API. The HF repos `ACE-Step/...` now redirect to `ACE-Music/...`.

| component (folder in `model_cache\checkpoints\`) | what paattu uses it for | licence found | where it is stated | commercial use |
|---|---|---|---|---|
| ACE-Step 1.5 **code** (`ACE-Step-1.5\`, commit 2e59c9d) | the generator imports it | **MIT** | `ACE-Step-1.5\LICENSE` file ([GitHub](https://github.com/ACE-Step/ACE-Step-1.5/blob/main/LICENSE)) | yes |
| **DiT** 2B turbo (`acestep-v15-turbo\`) | makes the music | **MIT** | repo-level licence tag + model card `checkpoints\README.md` ([HF: ACE-Music/Ace-Step1.5](https://huggingface.co/ACE-Music/Ace-Step1.5)). No licence file inside the folder. | yes |
| **VAE** (`vae\`) | turns latents into audio | **MIT** | the same repo-level tag/model card as the DiT. No licence file inside the folder. | yes |
| **Text encoder** (`Qwen3-Embedding-0.6B\`) | encodes caption + lyrics | **MIT** in the ACE-Step repo. The upstream model is **Apache-2.0** | ACE-Step repo tag; upstream [HF: Qwen/Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) (`license: apache-2.0`) | yes. Apache-2.0 allows commercial use. If you ever **redistribute the weights**, keep Qwen's licence and notice with them. paattu doesn't redistribute them. |
| **LM** (`acestep-5Hz-lm-1.7B\`) | downloaded only because ACE-Step checks for it. paattu runs **DiT-only** (`thinking=False`), so the LM is never used to make a song | **MIT** in the ACE-Step repo. The card says "Pretrain from **Qwen3-1.7B**", which is **Apache-2.0** | ACE-Step model card table; upstream [HF: Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) (`license: apache-2.0`, LICENSE file) | yes (same Apache-2.0 note) |
| **DiT XL turbo** (only on Colab / HF Space) | the bigger model | **MIT** | repo-level tag ([HF: ACE-Music/acestep-v15-xl-turbo](https://huggingface.co/ACE-Music/acestep-v15-xl-turbo)) | yes |

Result: **every component is MIT or Apache-2.0, and both allow commercial use.** Nothing is non-commercial, so there is no red warning.

What could not be verified:
- The four checkpoint folders have **no licence file of their own**. The only statement that covers them is the repo-level `license: mit` tag and the model card. That is normal on Hugging Face, but it is a single source.
- The model card says the training data is "licensed, royalty-free and synthetic". That is ACE-Step's own claim. paattu cannot check it.
- The weights downloaded to your PC have no checksums recorded against a licence. If the HF repo's licence ever changes, it applies to new downloads. Keep this table's date in mind.

- ACE-Step 1.5's **code and model weights** are released under the **MIT licence**. MIT is one of the most permissive licences: you may use, change and sell, including commercially. The main condition is that the licence notice stays with copies of the software itself.
- MIT says nothing that limits what you do with the **music you generate**. That is why ACE-Step is the only music model this project uses.
- The pipeline writes "ACE-Step 1.5 (MIT)", the model name and the seed into the comment tag of every `final.wav` and `final.mp3`. That is a useful record of how each song was made.

### The other tools

| tool | licence | how it is used |
|---|---|---|
| faster-whisper / whisper | MIT | Only to *analyse* takes (scoring, video timing). Nothing it makes is sold. |
| demucs | MIT | Optional, to split vocals from music. |
| ffmpeg | LGPL/GPL (it depends on the build) | Run as a separate program, not bundled with your product. |
| Noto Sans Tamil | SIL Open Font License | Free to use in videos you sell. |
| Python packages (typer, rich, pydantic, httpx, rapidfuzz, pyloudnorm...) | permissive (MIT/BSD/Apache) | Program code only. |

### Lyrics from LLMs (Gemini, Groq, Ollama, or a chatbot you paste into)

- The lyrics are written by a third-party service. Each one has its own terms. Generally, the free tiers of Gemini and Groq let you use the outputs, but check each provider's current terms for commercial use.
- Treat LLM lyrics as a **draft**. Read them, fix them, make them personal. That also lowers the chance of an accidental copy.
- The prompt tells the LLM "100% original, never quote or paraphrase any film song". Lyrics QA also blocks known phrases from `data\banned_phrases.txt`. Neither of these is a guarantee. Your own read-through is the real check.

## What not to use

### Suno (free tier)

- Songs made on Suno's **free plan** are licensed for **non-commercial use only**. You may not sell them or use them in paid work.
- Don't import Suno free-tier audio into a run with `--import`. paattu cannot tell where audio came from. That is your responsibility.
- (A paid Suno plan has different terms. A "Suno import" is only an idea for later, see [11_ROADMAP.md](11_ROADMAP.md). If it is ever built, it must only be used with audio you have commercial rights to.)

### Meta MusicGen

- The MusicGen **code** is MIT, but the **model weights** are licensed **CC-BY-NC 4.0**. "NC" means **non-commercial**. Anything made with them can't be sold.
- So MusicGen is not used and should not be added as a backend.

## Content rules

### No film tunes or lyrics

- Don't ask for a song "like [film song]". Don't reuse a film tune, a famous hook or a lyric line, even a short one. Copyright covers melodies and lyrics.
- Don't put film names, song titles or composer names in briefs, moods, memories or preset style tags.
- When a customer asks for a specific film song, offer an original song "in a similar mood" using a preset (`kuthu`, `melody`, ...).
- Add famous hooks you know of to `data\banned_phrases.txt` (one per line, Tamil script or Tanglish). Lyrics QA then rejects them.

### No voice cloning of real singers

- Don't try to make the song sound like a specific real singer, and don't advertise it that way ("in SPB's voice", "sounds like Anirudh"). A person's voice and name are protected (personality rights), and Indian courts have protected famous singers against AI imitation.
- Use only generic descriptions: `clear female tamil vocals`, `soft male voice`. That is what paattu's caption does.
- Don't put real singers' names in style tags or briefs.

### Real people in lyrics

- The recipient's name and memories come from the buyer. Only use details the buyer gives you, and nothing hurtful, private or embarrassing about anyone.

## What to tell customers

Keep it simple, honest and written down (in your shop listing or invoice):

- "This is an **original song** made for you with AI tools, then checked and finished by us."
- "Licence: **for personal use and use on your own channel / social media**." That covers birthday videos, WhatsApp, Instagram Reels and YouTube on their own channel.
- "Not for resale, not for registering with music distributors or Content ID, and not for TV / film / ad broadcast without a separate agreement."
- "The voice is AI-generated and does not imitate any real singer."
- Previews are watermarked (beep every 6 s). Send `final.*` only after payment.

Why "personal / channel use" and not "full rights":

- It sets clear expectations, so a customer won't try to register the song with Content ID and cause claims on *other* people's videos (or yours).
- The legal status of copyright in AI-generated music is still unsettled in many countries. A limited licence is honest and safer than promising exclusive ownership you may not be able to give.
- Business customers who want broadcast or ad use can buy a separate, clearly described licence.

## Checklist before delivering a song

- [ ] Made with ACE-Step 1.5 through paattu (not Suno free, not MusicGen).
- [ ] Lyrics read through by you. No film lines, no real singer, composer or film names.
- [ ] Lyrics QA passed, or any override was for a reason you understand.
- [ ] You listened to the final song yourself. The name is pronounced acceptably.
- [ ] `report.md` checked (PASS, or FAIL for a reason you accept).
- [ ] Preview sent first. Final files after payment. (`python -m paattu deliver RUN` puts both sets, with ready messages, in `RUN\deliver\`.)
- [ ] Licence wording ("personal / channel use") given to the customer. `whatsapp_message.txt` has the line "Licence: for personal use and your own channel / social media."
