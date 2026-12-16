"""All settings in one place. Edit here, not inside other files."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ORDERS_DIR = ROOT / "orders"
TEMPLATES_DIR = ROOT / "templates" / "lyrics"

ORDERS_CSV = DATA_DIR / "orders.csv"
OUTREACH_CSV = DATA_DIR / "outreach.csv"

BRAND = "Tamil Song Studio"
REVENUE_TARGET = 5000          # rupees, collected (not profit)
TARGET_DATE = "2027-01-11"

# Packages: price in rupees + scope. Keep in sync with Notion pricing table.
PACKAGES = {
    "starter":  {"price": 599,  "label": "Personal Song Starter", "video": False, "revisions": 1, "hours": 48},
    "standard": {"price": 999,  "label": "Personal Song Standard", "video": True,  "revisions": 1, "hours": 48},
    "premium":  {"price": 1499, "label": "Personal Song Premium",  "video": True,  "revisions": 2, "hours": 24},
    "creator":  {"price": 599,  "label": "Creator Intro",          "video": False, "revisions": 1, "hours": 48},
}
LAUNCH_PRICE = {"standard": 799}   # first 5 paid clients only
LAUNCH_SLOTS = 5
ADVANCE_PCT = 50

# Music generator. "manual" = you generate in the web UI and drop the file in.
# "ace_space" = call a Hugging Face Space via gradio_client (free, may queue).
GENERATOR = "manual"
ACE_SPACE_ID = "ACE-Step/Ace-Step-v1.5"   # check the real Space id on Hugging Face
ACE_API_NAME = None                        # fill after running: python -m studio space-info

# Preview watermark
PREVIEW_SECONDS = 20
WATERMARK_EVERY_SEC = 6       # beep tag interval if no voice tag file
VOICE_TAG_FILE = ROOT / "templates" / "voice_tag.mp3"   # optional: record "Tamil Song Studio preview"
