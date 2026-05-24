"""Central config loader. Reads .env and profile.yaml once."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).parent.resolve()
DATA_DIR = ROOT / "data"
TAILORED_DIR = DATA_DIR / "tailored_resumes"
CHROME_PROFILE_DIR = DATA_DIR / "chrome_profile"
SCREENSHOT_DIR = DATA_DIR / "screenshots"
STATE_DIR = DATA_DIR / "state"
TRACKER_PATH = DATA_DIR / "applications.xlsx"
RESUME_DOCX = ROOT / "resume_master.docx"
RESUME_MD = DATA_DIR / "resume_master.md"
PROFILE_PATH = ROOT / "profile.yaml"

for d in (DATA_DIR, TAILORED_DIR, CHROME_PROFILE_DIR, SCREENSHOT_DIR, STATE_DIR):
    d.mkdir(parents=True, exist_ok=True)

load_dotenv(ROOT / ".env")


def env(key: str, default: str | None = None, *, required: bool = False) -> str:
    val = os.environ.get(key, default)
    if required and not val:
        raise RuntimeError(f"Missing required env var: {key}")
    return val or ""


def load_profile() -> dict[str, Any]:
    if not PROFILE_PATH.exists():
        raise FileNotFoundError(f"profile.yaml not found at {PROFILE_PATH}")
    with PROFILE_PATH.open() as f:
        return yaml.safe_load(f) or {}


TELEGRAM_BOT_TOKEN = env("TELEGRAM_BOT_TOKEN")
OWNER_CHAT_ID = env("OWNER_CHAT_ID")
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = env("ANTHROPIC_MODEL", "claude-opus-4-7")
GMAIL_ADDRESS = env("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = env("GMAIL_APP_PASSWORD")
NOTIFICATION_EMAIL = env("NOTIFICATION_EMAIL", "sindhujamallappa@gmail.com")
