"""Gravação das notas aprovadas."""

import re
from datetime import datetime
from pathlib import Path

import config


def safe_filename(name: str | None, now: datetime) -> str:
    stem = re.sub(r"[^\w\-]+", "_", (name or "").strip())[:60].strip("_")
    stamp = now.strftime("%Y-%m-%d_%H%M%S")
    return f"{stamp}_{stem}.txt" if stem else f"{stamp}.txt"


def save_note(text: str, name: str | None = None) -> Path:
    path = config.NOTES_DIR / safe_filename(name, datetime.now())
    config.NOTES_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")
    return path
