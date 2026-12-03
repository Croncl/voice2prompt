"""Fila de jobs em SQLite (ADR 0004). Na F0 só se enfileira; o worker que consome chega na F2."""

import json
import sqlite3

from knowledge.db import new_id, now_iso


def enqueue(conn: sqlite3.Connection, kind: str, payload: dict | None = None, priority: int = 0) -> str:
    job_id = new_id()
    conn.execute(
        "INSERT INTO jobs (id, kind, payload, priority, created_at) VALUES (?, ?, ?, ?, ?)",
        (job_id, kind, json.dumps(payload or {}, ensure_ascii=False), priority, now_iso()),
    )
    return job_id


def pending(conn: sqlite3.Connection, kind: str | None = None) -> list[sqlite3.Row]:
    sql = "SELECT * FROM jobs WHERE status = 'pending'"
    args: tuple = ()
    if kind:
        sql += " AND kind = ?"
        args = (kind,)
    return conn.execute(sql + " ORDER BY priority DESC, created_at", args).fetchall()
