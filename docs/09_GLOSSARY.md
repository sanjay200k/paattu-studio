# Glossary

Every technical word used in these docs, in plain English. Sorted A to Z.

| term | meaning |
|---|---|
| **ACE-Step 1.5** | The free, open AI music model this project uses. You give it a style description and lyrics, and it makes a full song with singing. MIT licence. |
| **activate** | To turn on a Python environment: `.venv\Scripts\Activate.ps1`. The prompt then starts with `(.venv)`. |
| **aksharam** | A Tamil letter as a unit of sound (க, கா, கி...). paattu counts aksharams as syllables. A consonant with a pulli (க்) is a half-beat and is not counted. |
| **API** | "Application Programming Interface": a way for one program to talk to another, for example paattu asking Groq for lyrics over the internet. |
| **API key** | A secret password-like code that lets your program use an online service (Gemini, Groq). Keep it in `.env`. Never share it. |
| **archive** | `RUN\archive\<time>\`: where old takes, transcripts, scores and `final\` are moved before new takes are generated, so nothing is lost. `--replace` deletes them instead. |
| **ASS** | "Advanced SubStation Alpha", a subtitle file format with fonts, colours and positions. paattu writes `.ass` files and ffmpeg burns them into the videos. |
| **backend** | The thing that does one job behind the scenes. Lyrics backends: gemini, groq, ollama, manual. Music backends: local, hf_space, colab. |
| **base seed** | The seed of take 1. Take 2 uses base seed + 1, and so on. |
| **beam size** | How many guesses whisper keeps open at once while transcribing. Higher is a bit more accurate and slower. paattu uses 5. |
| **bfloat16 (bf16)** | A 16-bit number format with the same range as 32-bit numbers but less precision. Used on the GTX 1650 because float16 overflowed there (silent takes). |
| **bitrate (kbps)** | How much data per second an MP3 uses. 320 kbps = top quality (final.mp3). 96 kbps = clearly lower (preview). |
| **BPM** | Beats per minute: the tempo. 75 is slow (lofi), 132 is fast (kuthu). |
| **brief** | The small YAML file that describes a song: name, occasion, memories, preset. |
| **caption** | The style text sent to ACE-Step: the preset's style tags + mood + voice. |
| **chatbot** | A website or app where you type to a text AI, such as Gemini, ChatGPT or Claude. You use one to write lyrics in manual mode. |
| **chcp 65001** | A Windows command that switches the console to UTF-8, so Tamil can be shown. |
| **checkpoint** | A saved model file (the weights). ACE-Step's checkpoints are in `model_cache\checkpoints`. |
| **chorus** | The part of a song that repeats and has the main message. Here it holds the name. Tag: `[chorus]`. |
| **clarity mode** | `--clarity`: the song is made 10 % slower and the caption asks for "clear diction, slow vocal delivery, vocals upfront", so the words are easier to understand. |
| **CLI** | "Command-line interface": a program you use by typing commands, like `python -m paattu make`. |
| **clipping** | Distortion when audio is louder than the maximum a file can hold. The tops of the sound waves are cut off flat. |
| **Colab** | Google Colaboratory: free notebooks in the browser that run on Google's computers, with a free T4 GPU for a limited time. |
| **comment line** | A line that starts with `#`. Programs skip it. In `response.txt`, paste below these lines. |
| **compute capability** | NVIDIA's version number for a GPU's features. GTX 1650 = 7.5 (Turing). 8.0 and up = Ampere (RTX 30xx) and newer. |
| **CPU offload** | Keeping parts of a model in normal RAM and moving each part to the GPU only while it is used. It saves VRAM, but it is slower and needs more RAM. |
| **CUDA** | NVIDIA's system that lets programs (like torch) do maths on the graphics card. "CUDA 12.8" is a version. Your driver must support at least the version torch was built for. |
| **CUDA out of memory (OOM)** | The GPU ran out of VRAM. paattu's generator then tries smaller settings automatically. |
| **dBFS** | Decibels relative to full scale. 0 dBFS is the loudest a digital file can be. Everything else is negative. |
| **dBTP** | Decibels true peak. Like dBFS, but it includes the peaks between samples. -1 dBTP or lower is safe. |
| **deliver folder** | `RUN\deliver\`, made by `python -m paattu deliver RUN`: the files to send to the customer (`preview.mp3` before payment; `final.mp3`, the videos and lyrics after) and two ready WhatsApp messages. |
| **demucs** | A free tool (MIT) that separates a song into vocals and music ("stems"). Optional in paattu. |
| **diffusion** | The way ACE-Step makes audio: it starts from random noise and removes noise step by step until music appears. |
| **DiT** | "Diffusion Transformer": the main part of ACE-Step that does the diffusion steps. |
| **dtype** | "Data type": the number format a model computes in (float32, float16, bfloat16). Smaller formats use less memory. |
| **English song** | A song with English lyrics. It works today only with `language: tanglish`, and the score always says FAIL. See [recipe C](recipes.md#c-make-an-english-song). |
| **.env** | A text file of settings and secrets (`NAME=value`) that paattu reads at start. Never committed to git. |
| **ETA** | Estimated time of arrival: how long generation will take, printed before each local generation from your own past timings (`model_cache\timings.json`). |
| **ffmpeg / ffprobe** | Free command-line tools to convert, cut, measure and combine audio and video. ffprobe reads facts about a file (such as its length). |
| **fine-tune** | Training an existing model a bit more on your own examples, so it gets better at one thing (such as Tamil pronunciation). |
| **float16 (fp16) / float32 (fp32)** | 16-bit and 32-bit number formats. fp32 is the most precise and the biggest. |
| **fuzzy matching** | Comparing texts by how *similar* they are (0–100 %), not by exact equality. `சூர்யின்` vs `சூரியன்` = 80 %. paattu uses the RapidFuzz library. |
| **G2P** | "Grapheme to phoneme": turning written letters into pronunciation symbols. Planned, not built. |
| **GPU** | Graphics card. AI models run much faster on it. Yours is an NVIDIA GeForce GTX 1650 with 4 GB. |
| **gradio / gradio_client** | Gradio makes web demos for AI models. gradio_client lets a Python program call such a demo, which is how the hf_space backend works. |
| **hash (sha1)** | A short fingerprint of a file's bytes. Different audio → different hash. paattu names whisper transcripts after the take's hash, so a new take never reuses an old transcript. |
| **heartbeat** | A time stamp the worker writes every 5 s to `server.json`. Older than 30 s means the worker crashed or hung, and paattu ignores it. |
| **here-string** | Text between `@'` and `'@` in PowerShell. PowerShell keeps it as text and does not run it. |
| **HF Space** | A web demo on Hugging Face. The official ACE-Step one is `ACE-Step/Ace-Step-v1.5`. |
| **HF_TOKEN** | Your Hugging Face access token (a secret). It gives more free GPU time on Spaces. |
| **Hugging Face (HF)** | A website that hosts AI models and demos ("Spaces"). ACE-Step's weights download from there. |
| **inference** | Running a trained model to get a result (as opposed to training it). |
| **inference steps** | How many diffusion steps ACE-Step uses for a take. Turbo models are made for 8. Fewer (4) is faster and uses less memory, at slightly lower quality. |
| **instrumental** | Music without singing. The `jingle` and `reel_background` presets. |
| **int8 quantisation** | Storing model weights as 8-bit whole numbers instead of 16/32-bit numbers. It roughly halves the memory, with a small quality cost. Used on 4 GB GPUs. |
| **JSON** | A text format for data: `{"key": "value"}`. `job.json`, `run.json`, `qa.json` use it. |
| **lenient recall** | Recall where sound-alike Tamil letters count as the same (ள/ழ/ல, ண/ந/ன, ற/ர, long/short vowels). Used for ranking; the PASS/FAIL bar uses strict recall. |
| **LLM** | "Large language model": a text AI (Gemini, Llama on Groq). Here it writes the lyrics. |
| **LM (ACE-Step)** | ACE-Step's optional language model that can plan a song. paattu doesn't use it ("DiT-only"), because the lyrics and caption come from paattu. Its files are still downloaded, because ACE-Step checks for them. |
| **LoRA** | "Low-Rank Adaptation": a cheap way to fine-tune a big model by training a small add-on file. Planned for better Tamil. Not built. |
| **loudnorm** | ffmpeg's filter that sets a file to a target loudness (here -14 LUFS). "Two-pass" = measure first, then apply exactly. |
| **LRA** | "Loudness range": how much the loudness changes through a song. |
| **LUFS** | "Loudness Units relative to Full Scale": how loud a song feels to people, measured over the whole song. Streaming sites play music at about -14 LUFS. |
| **manual paste** | You copy `prompt.txt` into a chatbot and paste the answer into `response.txt`. This guide uses this mode. |
| **mastering** | The final polish of a song: trimming, fades, setting the loudness, exporting. Done by `post.py`. |
| **Mermaid** | A text language for drawing diagrams in Markdown. GitHub and PyCharm show them as pictures. |
| **meta.json** | The generator's record of a batch of takes (time, VRAM, fallbacks). It is also used to check a Colab zip belongs to the right run. |
| **mock** | A fake replacement used in tests, for example a fake LLM that returns fixed lyrics. |
| **model** | A trained AI program, stored as weights. |
| **MP3 / WAV** | Two kinds of sound file. MP3 is small, good for sending. WAV is big, with full quality. |
| **NaN** | "Not a number": a broken result of a maths overflow. NaN audio = silence. |
| **normalise (text)** | Making text comparable: same Unicode form, no punctuation, lower case. |
| **Noto Sans Tamil** | A free Google font with Tamil letters (SIL Open Font License). Used in the videos. |
| **Ollama** | A program that runs LLMs on your own PC. |
| **parameters (2B, 4B)** | The number of learned values in a model. 2B = 2 billion. More is usually better quality but needs more memory. |
| **pick** | To choose the take that becomes the final song: `python -m paattu pick RUN N`. It makes the `final\` folder. |
| **pipeline** | A chain of steps where each step's output is the next step's input: brief → lyrics → music → final files. |
| **PowerShell** | The Windows program that runs typed commands. PyCharm's Terminal tab uses it. |
| **preset** | A ready-made music style in `presets\`: style tags, BPM, structure, default length. |
| **preview** | A short, low-quality, watermarked part of the song you can send before payment. |
| **probe** | A quick health check. `doctor` probes the ACE-Step venv for torch, CUDA and ACE-Step. |
| **prompt (chatbot)** | The text you send to a chatbot. paattu writes it into `prompt.txt`. |
| **prompt (terminal)** | The text at the start of the line where you type, such as `(.venv) PS F:\...>`. It shows that the terminal is ready. |
| **pulli** | The dot above a Tamil consonant (்) that removes its vowel: க → க். |
| **PyCharm** | The program you use to open the project, edit files and type commands. |
| **pydantic** | A Python library that checks data against a class and gives clear error messages. Used for briefs and presets. |
| **pytest** | The Python testing tool. `python -m pytest` runs all tests. |
| **QA** | "Quality assurance": automatic checks. Lyrics QA checks lyrics before generation. |
| **quality bar** | paattu's fixed PASS/FAIL rules for a finished song. |
| **quota** | A limit on how much of a free service you may use in a time period (Space GPU seconds, Colab GPU hours, API calls). |
| **RAM** | The computer's normal working memory (16 GB installed on your PC, 15.9 GB usable by Windows). Not the same as VRAM. |
| **rating** | Your 1–5 scores for clarity and overall, given with `python -m paattu listen`. Rated takes rank above unrated ones. |
| **raw take** | A take straight from the AI model (`takes\take_01.wav`), before mastering. |
| **recall** | The share of lyric words that whisper recognised in a take. 0.70 (70 %) is the bar. |
| **resume** | Continue a run from the last finished stage. |
| **romanise** | To write Tamil in English letters by sound: காலை → kaalai. |
| **rotate a key** | To make a new API key and delete the old one, after someone may have seen it. |
| **run / run folder** | One song attempt: a folder in `runs\` with everything about it. |
| **run id (short id)** | The time part of a run folder's name, for example `115951` in `20261218-115951_birthday-divya`. Commands accept it in place of the full name. paattu shows it in big digits while you paste lyrics, so you open the right folder. |
| **sample rate (48 kHz)** | How many sound measurements per second are stored. 48,000 is the video/pro standard. |
| **section tag** | A line like `[verse]` or `[chorus]` that marks a part of the song. |
| **seed** | The starting number for the model's randomness. Same seed + same settings = the same take. A different seed gives a different take. |
| **server (worker)** | A background ACE-Step process (`python -m paattu server start`) that keeps the model loaded, so each job skips the ~6 minute load. Jobs reach it through a folder queue in `model_cache\server\`. |
| **silencedetect** | ffmpeg's filter that finds quiet parts. |
| **slug** | A short, safe name for folders: `birthday-priya`. |
| **stems** | The separate parts of a song, here vocals and "no vocals" (music). |
| **strict recall** | Recall with plain fuzzy matching, no letter folding. The quality bar needs at least 70 %. |
| **subprocess** | A separate program started by another program. paattu starts the ACE-Step Python as a subprocess. |
| **subtitles** | The lyric lines shown in the video. |
| **T4** | The NVIDIA GPU (16 GB) that free Google Colab gives you. |
| **take** | One generated version of the song. Several takes = several tries with different seeds. |
| **Tanglish** | Tamil written in English letters, as on WhatsApp: "Happy birthday Priya". |
| **terminal** | The window where you type commands. |
| **text encoder** | The part of ACE-Step that turns the caption and lyrics into numbers the music model understands (Qwen3-Embedding-0.6B). |
| **torch (PyTorch)** | The machine-learning library ACE-Step is built on. "cu128" in its version = built for CUDA 12.8. |
| **transcript** | The text whisper heard in a take. |
| **transliteration** | Writing a word in another script by sound: Priya → பிரியா. |
| **true peak** | The real highest point of a sound wave, including the peaks between samples. |
| **turbo model** | An ACE-Step model trained to need only about 8 steps (fast). `acestep-v15-turbo` (2B), `acestep-v15-xl-turbo` (4B). |
| **Typer** | The Python library that makes paattu's commands and `--help` pages. |
| **UTF-8** | The standard way to store text of every language, Tamil included, in files. All paattu files use it. |
| **uv** | A very fast Python package installer. Used to build `acestep-venv`. |
| **VAE** | "Variational autoencoder": the part of ACE-Step that turns the model's internal numbers ("latents") into real sound. |
| **venv** | A "virtual environment": a private folder of Python packages for one project. paattu uses `.venv`, ACE-Step uses `acestep-venv`. |
| **verdict** | The PASS/FAIL decision with every check, stored in `run.json`. `runs`, `report` and `pick` read it. |
| **VRAM** | The graphics card's own memory (4 GB on the GTX 1650). Models must fit in it, or be offloaded. |
| **watermark** | A mark that makes a preview unusable as the real thing: here a beep every 6 s. |
| **weights** | The learned numbers inside a model, stored in files (checkpoints). ACE-Step's are about 10 GB. |
| **whisper / faster-whisper** | OpenAI's speech-recognition model, and a faster version of it. paattu uses it to check that the words are understandable. MIT licence. |
| **YAML** | A simple text format of `key: value` lines. Briefs and presets use it. |
| **ZeroGPU** | Hugging Face's shared free GPUs for Spaces. A GPU is lent to you for each call, within a quota. |
