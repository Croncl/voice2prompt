"""Gravação das notas aprovadas (TXT ou Markdown)."""

import re
from datetime import datetime
from pathlib import Path
from typing import Literal

import config

Format = Literal["txt", "md"]


def safe_filename(name: str | None, now: datetime, ext: Format = "txt") -> str:
    stem = re.sub(r"[^\w\-]+", "_", (name or "").strip())[:60].strip("_")
    stamp = now.strftime("%Y-%m-%d_%H%M%S")
    return f"{stamp}_{stem}.{ext}" if stem else f"{stamp}.{ext}"


def save_note(text: str, name: str | None = None, ext: Format = "txt") -> Path:
    path = config.NOTES_DIR / safe_filename(name, datetime.now(), ext)
    config.NOTES_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(text.strip() + "\n", encoding="utf-8")
    return path
