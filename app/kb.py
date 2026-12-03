"""Ponte entre a Captura e a base de conhecimento (pacote `knowledge`).

Regra da ADR 0001: a Captura nunca falha por causa da base. Erros aqui viram log, e a
transcrição/gravação da nota seguem normalmente.
"""

import logging
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

import config
from knowledge import capture
from knowledge.db import connect, new_id

log = logging.getLogger("voice2prompt.kb")
T = TypeVar("T")


def db_path() -> Path:
    return config.DATA_DIR / "knowledge.db"


def _safe[T](fn: Callable[..., T], *args, **kwargs) -> T | None:
    try:
        conn = connect(db_path())
        try:
            return fn(conn, *args, **kwargs)
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        log.exception("Falha na base de conhecimento (a Captura segue sem ela)")
        return None


def store_audio(tmp_path: str, suffix: str, utterance_id: str, created: str) -> str | None:
    """Move o áudio temporário para DATA_DIR/audio/AAAA/MM/<id><ext>. Devolve o caminho relativo."""
    if not config.KEEP_AUDIO:
        return None
    if not re.fullmatch(r"\.[a-z0-9]{1,5}", suffix.lower()):  # a extensão vem do cliente
        suffix = ".webm"
    try:
        rel = Path("audio") / created[:4] / created[5:7] / f"{utterance_id}{suffix}"
        dst = config.DATA_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(tmp_path, dst)
        return rel.as_posix()
    except Exception:  # noqa: BLE001
        log.exception("Falha ao guardar o áudio")
        return None


def record_utterance(tmp_path: str, suffix: str, tr, source: str = "app") -> str | None:
    """Guarda a fala (e o áudio, se KEEP_AUDIO). Devolve o id ou None se a base falhou."""
    from datetime import datetime

    uid = new_id()
    audio = store_audio(tmp_path, suffix, uid, datetime.now().strftime("%Y-%m-%d"))
    saved = _safe(
        capture.add_utterance,
        utterance_id=uid,
        raw_text=tr.text,
        audio_path=audio,
        duration_s=tr.duration_s,
        language=tr.language,
        stt_model=tr.model,
        stt_params=tr.params,
        stt_seconds=tr.seconds,
        source=source,
    )
    if saved is None and audio:  # sem registro, o áudio ficaria órfão
        (config.DATA_DIR / audio).unlink(missing_ok=True)
    return saved


def set_reviewed(utterance_id: str, text: str) -> bool:
    """Texto vazio desfaz a revisão (a fala volta a "não revisada")."""
    return bool(_safe(capture.set_reviewed, utterance_id, text.strip() or None))


def list_utterances(limit: int = 200) -> list[dict]:
    return _safe(capture.list_utterances, limit) or []


def audio_file(utterance_id: str) -> Path | None:
    """Arquivo de áudio da fala, só se estiver mesmo dentro de DATA_DIR."""
    row = _safe(capture.get_utterance, utterance_id)
    if row is None or not row["audio_path"]:
        return None
    base = config.DATA_DIR.resolve()
    path = (base / row["audio_path"]).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        return None
    return path


def set_keep(utterance_id: str, keep: bool) -> bool:
    return bool(_safe(capture.set_keep_for_training, utterance_id, keep))


def delete_utterance(utterance_id: str) -> bool:
    """Apaga a fala e o áudio. Aqui erros sobem: apagar dado pessoal não pode falhar em silêncio."""
    conn = connect(db_path())
    try:
        audio = capture.delete_utterance(conn, utterance_id)
    finally:
        conn.close()
    if audio is False:
        return False
    if audio:
        (config.DATA_DIR / audio).unlink(missing_ok=True)
    return True


def save_record(replace: str | None = None, **kwargs) -> str | None:
    """Registra a nota; com `replace` (arquivo salvo antes), atualiza aquele registro."""
    if replace:
        rid = _safe(capture.update_record, replace, **kwargs)
        if rid:
            return rid
    return _safe(capture.save_record, **kwargs)
