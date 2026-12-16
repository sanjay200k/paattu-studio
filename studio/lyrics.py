"""Build lyrics drafts from templates + an AI prompt you paste into a free chatbot."""
from string import Template
from . import config

OCCASION_TEMPLATE = {
    "birthday": "birthday.txt",
    "anniversary": "love.txt",
    "love": "love.txt",
    "proposal": "love.txt",
    "family": "family.txt",
    "parents": "family.txt",
    "creator": "creator.txt",
}


def template_for(occasion):
    name = OCCASION_TEMPLATE.get(occasion.lower().strip(), "birthday.txt")
    return (config.TEMPLATES_DIR / name).read_text(encoding="utf-8")


def draft(order):
    mems = [m.strip() for m in order.get("memories", "").split("|") if m.strip()]
    mems += ["[memory]"] * (3 - len(mems))
    t = Template(template_for(order.get("occasion", "birthday")))
    return t.safe_substitute(
        name=order.get("recipient", "[name]"),
        nickname=order.get("pronunciation") or order.get("recipient", "[name]"),
        mem1=mems[0], mem2=mems[1], mem3=mems[2],
        relationship=order.get("relationship", ""),
        channel=order.get("recipient", "[channel]"),
    )


def ai_prompt(order):
    """Prompt to paste into Claude/ChatGPT free. You still fix the Tamil by hand."""
    pkg = config.PACKAGES[order["package"]]
    length = "10-20 second intro jingle" if order["package"] == "creator" else (
        "about 1 minute (1 verse + chorus)" if order["package"] == "starter" else "full song (2 verses, chorus x3, bridge)")
    return f"""Write Tamil song lyrics in Tamil script AND in Tanglish (Tamil in English letters).
Occasion: {order.get('occasion')}
Recipient name: {order.get('recipient')} (pronounce: {order.get('pronunciation') or order.get('recipient')})
Relationship to buyer: {order.get('relationship')}
Memories to include: {order.get('memories', '').replace('|', '; ')}
Mood: {order.get('mood')}
Length: {length}
Rules:
- Put the name in the chorus at least twice.
- Simple, natural spoken Tamil. No heavy literary words.
- No lines from film songs. Fully original.
- Mark sections: [verse], [chorus], [bridge].
Package: {pkg['label']}"""


def music_prompt(order):
    """Style tags for ACE-Step / any music model."""
    mood = (order.get("mood") or "happy").lower()
    styles = {
        "happy": "tamil pop, upbeat, acoustic guitar, tabla, bright, 110 bpm",
        "emotional": "tamil melody, soft piano, strings, emotional, slow, 75 bpm",
        "romantic": "tamil romantic melody, flute, soft percussion, warm, 85 bpm",
        "fun": "tamil fun pop, claps, ukulele, playful, 120 bpm",
        "kuthu": "tamil kuthu, parai drums, energetic, folk dance, 130 bpm",
    }
    return styles.get(mood, styles["happy"]) + ", clear male/female tamil vocals"
