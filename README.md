# Tamil Song Studio - Base Toolkit v0.1

Free-tools base for the personalized Tamil song business.
Tracks orders and outreach, writes lyric drafts and AI prompts, makes watermarked previews and final files, prints WhatsApp messages.

## Setup (one time)

1. Install Python 3.10+.
2. Install ffmpeg:
   - Windows: `winget install ffmpeg`
   - Mac: `brew install ffmpeg`
   - Linux: `sudo apt install ffmpeg`
3. Optional (only for auto-generation mode): `pip install -r requirements.txt`
4. Open `studio/config.py` and check prices, target and dates.

Run everything from this folder:

```
python -m studio help
```

## Daily flow for one order

```
python -m studio new-order            # asks questions, creates order + folder, prints advance message
python -m studio pay 20261216-01 400  # record advance
python -m studio lyrics 20261216-01   # lyrics_draft.txt + ai_prompt.txt
#   paste ai_prompt.txt into a free chatbot, fix the Tamil, save as lyrics.txt in the order folder
python -m studio generate 20261216-01 # saves music_prompt.txt, tells you where to generate
#   generate 4-6 versions in ACE-Step web demo, save best as raw.mp3 in the order folder
python -m studio preview 20261216-01  # 20-sec watermarked preview.mp3 + message
python -m studio pay 20261216-01 399  # record balance
python -m studio final 20261216-01    # final.mp3 (blocked until fully paid) + delivery message
#   make lyric video in CapCut/Canva from final.mp3, upload to Drive, send link
```

## Outreach + numbers

```
python -m studio outreach   # log each touch: channel, segment, stage (sent/replied/interest/sample/paid)
python -m studio today      # night checklist numbers, ₹ collected vs ₹5,000
python -m studio week       # Sunday review: stages by channel, avg minutes per order
python -m studio prices     # price list message (auto launch price for first 5 paid)
python -m studio list       # all orders
```

## Files

| Path | What |
| --- | --- |
| `data/orders.csv` | order tracker (open in Google Sheets / Excel) |
| `data/outreach.csv` | every outreach touch with its stage |
| `orders/<id>_<name>_<occasion>/` | lyrics, prompts, raw.mp3, preview.mp3, final.mp3 |
| `templates/lyrics/` | Tanglish lyric templates per occasion (edit freely) |
| `templates/voice_tag.mp3` | optional: record yourself saying "Tamil Song Studio preview"; used as watermark instead of beep |
| `studio/config.py` | all settings |

## Rules built in

- Launch price ₹799 for Standard only until 5 orders are fully paid, then ₹999.
- `final` refuses to run until the full price is recorded.
- Friends/family revenue shown separately from the ₹5,000 target.
- `today` warns when fewer than 25 messages were sent.

## Music generator modes (`config.GENERATOR`)

- `manual` (default): you generate in the ACE-Step web demo. Safe, always works.
- `ace_space`: calls the Hugging Face Space through `gradio_client`. Run `python -m studio space-info`,
  copy the right `api_name` into `config.ACE_API_NAME`, and adjust the arguments in `generator.py`.
  Free Spaces queue and change their API, so keep manual as fallback.
- Check `ACE_SPACE_ID` matches the real Space on Hugging Face before using either mode.

Never sell songs from a plan that forbids commercial use (e.g. Suno free).

## Upgrade ideas (later)

- Google Sheets sync instead of CSV
- Auto lyrics via free LLM API
- Lyric video auto-render with ffmpeg subtitles
- WhatsApp Business API messages
- Razorpay payment links
- Fine-tuned Tamil model
