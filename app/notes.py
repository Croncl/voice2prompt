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


NAME_RE = re.compile(r"^[\w\-]+\.(txt|md)$")


def _note_path(name: str) -> Path | None:
    """Caminho da nota dentro de NOTES_DIR, ou None se o nome for inválido ou não existir."""
    if not NAME_RE.fullmatch(name):
        return None
    path = config.NOTES_DIR / name
    return path if path.is_file() else None


def list_notes() -> list[dict]:
    if not config.NOTES_DIR.is_dir():
        return []
    items = []
    for p in config.NOTES_DIR.iterdir():
        if p.is_file() and NAME_RE.fullmatch(p.name):
            st = p.stat()
            items.append({"file": p.name, "size": st.st_size, "modified": st.st_mtime})
    return sorted(items, key=lambda n: n["modified"], reverse=True)


def read_note(name: str) -> str | None:
    path = _note_path(name)
    return path.read_text(encoding="utf-8") if path else None


def delete_note(name: str) -> bool:
    path = _note_path(name)
    if not path:
        return False
    path.unlink()
    return True
