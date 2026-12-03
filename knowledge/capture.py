"""Registros da Captura: falas (áudio + transcrição) e notas aprovadas (ADR 0001 e 0002)."""

import json
import sqlite3

from knowledge import jobs
from knowledge.db import new_id, now_iso


def add_utterance(
    conn: sqlite3.Connection,
    *,
    raw_text: str,
    audio_path: str | None = None,
    duration_s: float | None = None,
    language: str | None = None,
    stt_model: str | None = None,
    stt_params: dict | None = None,
    stt_seconds: float | None = None,
    utterance_id: str | None = None,
    source: str = "app",
) -> str:
    uid = utterance_id or new_id()
    with conn:
        conn.execute(
            """INSERT INTO utterances (id, created_at, audio_path, duration_s, language, raw_text,
                   stt_model, stt_params, stt_seconds, source)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                uid,
                now_iso(),
                audio_path,
                duration_s,
                language,
                raw_text,
                stt_model,
                json.dumps(stt_params or {}, ensure_ascii=False),
                stt_seconds,
                source,
            ),
        )
    return uid


def get_utterance(conn: sqlite3.Connection, utterance_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM utterances WHERE id = ?", (utterance_id,)).fetchone()


def list_utterances(conn: sqlite3.Connection, limit: int = 200) -> list[dict]:
    """Falas mais recentes primeiro (para revisar na tela)."""
    rows = conn.execute(
        """SELECT id, created_at, duration_s, language, raw_text, reviewed_text, keep_for_training,
                  audio_path IS NOT NULL AS has_audio, record_id, source
           FROM utterances ORDER BY created_at DESC, id DESC LIMIT ?""",
        (limit,),
    ).fetchall()
    return [
        dict(r) | {"keep_for_training": bool(r["keep_for_training"]), "has_audio": bool(r["has_audio"])}
        for r in rows
    ]


def set_reviewed(conn: sqlite3.Connection, utterance_id: str, text: str | None) -> bool:
    with conn:
        cur = conn.execute("UPDATE utterances SET reviewed_text = ? WHERE id = ?", (text, utterance_id))
    return cur.rowcount > 0


def set_keep_for_training(conn: sqlite3.Connection, utterance_id: str, keep: bool) -> bool:
    with conn:
        cur = conn.execute(
            "UPDATE utterances SET keep_for_training = ? WHERE id = ?", (int(keep), utterance_id)
        )
    return cur.rowcount > 0


def delete_utterance(conn: sqlite3.Connection, utterance_id: str) -> str | None | bool:
    """Apaga a fala. Devolve o audio_path (para o chamador apagar o arquivo), None se não havia áudio,
    ou False se a fala não existe."""
    row = get_utterance(conn, utterance_id)
    if row is None:
        return False
    with conn:
        conn.execute("DELETE FROM utterances WHERE id = ?", (utterance_id,))
    return row["audio_path"]


def update_record(
    conn: sqlite3.Connection,
    old_note_file: str,
    *,
    final_text: str,
    note_file: str | None,
    title: str | None = None,
    mode: str | None = None,
    inputs: list[str] | None = None,
    utterance_ids: list[str] | None = None,
) -> str | None:
    """Atualiza a nota já registrada para `old_note_file` (salvou de novo após editar).
    Devolve o id, ou None se não havia registro para esse arquivo."""
    row = conn.execute(
        "SELECT id FROM records WHERE note_file = ? ORDER BY created_at DESC LIMIT 1", (old_note_file,)
    ).fetchone()
    if row is None:
        return None
    rid = row["id"]
    with conn:
        conn.execute(
            "UPDATE records SET final_text = ?, note_file = ?, title = ?, mode = ?, inputs = ? WHERE id = ?",
            (final_text, note_file, title, mode, json.dumps(inputs or [], ensure_ascii=False), rid),
        )
        for uid in utterance_ids or []:
            conn.execute("UPDATE utterances SET record_id = ? WHERE id = ? AND record_id IS NULL", (rid, uid))
        jobs.enqueue(conn, "process_record", {"record_id": rid})
    return rid


def save_record(
    conn: sqlite3.Connection,
    *,
    final_text: str,
    note_file: str | None,
    title: str | None = None,
    mode: str | None = None,
    inputs: list[str] | None = None,
    utterance_ids: list[str] | None = None,
) -> str:
    """Grava a nota aprovada, liga as falas da sessão a ela e enfileira o processamento (F2)."""
    rid = new_id()
    with conn:
        conn.execute(
            """INSERT INTO records (id, created_at, title, mode, inputs, final_text, note_file)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                rid,
                now_iso(),
                title,
                mode,
                json.dumps(inputs or [], ensure_ascii=False),
                final_text,
                note_file,
            ),
        )
        for uid in utterance_ids or []:
            conn.execute("UPDATE utterances SET record_id = ? WHERE id = ? AND record_id IS NULL", (rid, uid))
        jobs.enqueue(conn, "process_record", {"record_id": rid})
    return rid
