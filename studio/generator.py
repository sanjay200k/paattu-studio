"""Music generation. Free modes only for now.

manual    : prints prompts; you generate in the ACE-Step web demo and save the file.
ace_space : calls the Hugging Face Space through gradio_client (free, may queue / change API).
"""
from pathlib import Path
from . import config


def space_info():
    from gradio_client import Client
    client = Client(config.ACE_SPACE_ID)
    client.view_api()


def generate(order, lyrics_text, style, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "music_prompt.txt").write_text(f"STYLE:\n{style}\n\nLYRICS:\n{lyrics_text}\n", encoding="utf-8")

    if config.GENERATOR == "manual":
        print("\n[manual mode] Generate 4-6 versions in the ACE-Step web demo:")
        print(f"  Space: https://huggingface.co/spaces/{config.ACE_SPACE_ID}")
        print(f"  Style + lyrics saved to: {out_dir / 'music_prompt.txt'}")
        print(f"  Save the best as: {out_dir / 'raw.mp3'}  (or .wav)")
        return None

    if config.GENERATOR == "ace_space":
        if not config.ACE_API_NAME:
            raise SystemExit("Set ACE_API_NAME in config.py first (run: python -m studio space-info)")
        from gradio_client import Client
        client = Client(config.ACE_SPACE_ID)
        # Argument names differ between Space versions; adjust after space-info.
        result = client.predict(style, lyrics_text, api_name=config.ACE_API_NAME)
        src = Path(result[0] if isinstance(result, (list, tuple)) else result)
        dst = out_dir / ("raw" + src.suffix)
        dst.write_bytes(src.read_bytes())
        print(f"Saved: {dst}")
        return dst

    raise SystemExit(f"Unknown GENERATOR: {config.GENERATOR}")
