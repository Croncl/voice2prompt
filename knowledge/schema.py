"""Migrações do esquema. Só acrescente itens ao fim da lista; nunca edite um já publicado.

O desenho completo (com as tabelas das próximas fases) está em docs/ARQUITETURA.md.
"""

MIGRATIONS: list[str] = [
    # 1 — F0: Captura (falas e notas) e fila
    """
    CREATE TABLE utterances (
        id               TEXT PRIMARY KEY,
        created_at       TEXT NOT NULL,
        record_id        TEXT REFERENCES records(id) ON DELETE SET NULL,
        audio_path       TEXT,              -- relativo a DATA_DIR; NULL se o áudio não foi guardado
        duration_s       REAL,
        language         TEXT,
        raw_text         TEXT NOT NULL,     -- saída do STT, nunca alterada
        reviewed_text    TEXT,              -- texto como estava na caixa ao organizar (pode ter sido editado)
        stt_model        TEXT,
        stt_params       TEXT,              -- JSON
        stt_seconds      REAL,              -- tempo de processamento (para o RTF)
        keep_for_training INTEGER NOT NULL DEFAULT 1
    );
    CREATE INDEX utterances_record ON utterances(record_id);

    CREATE TABLE records (
        id          TEXT PRIMARY KEY,
        created_at  TEXT NOT NULL,
        title       TEXT,
        mode        TEXT,
        inputs      TEXT,                   -- JSON: textos enviados ao LLM na sessão
        final_text  TEXT NOT NULL,          -- nota aprovada
        note_file   TEXT                    -- nome do TXT/MD em notes/
    );

    CREATE TABLE jobs (
        id          TEXT PRIMARY KEY,
        kind        TEXT NOT NULL,
        payload     TEXT NOT NULL DEFAULT '{}',
        status      TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'running', 'done', 'failed')),
        priority    INTEGER NOT NULL DEFAULT 0,
        attempts    INTEGER NOT NULL DEFAULT 0,
        run_after   TEXT,
        locked_by   TEXT,
        locked_at   TEXT,
        error       TEXT,
        created_at  TEXT NOT NULL,
        finished_at TEXT
    );
    CREATE INDEX jobs_queue ON jobs(status, priority DESC, created_at);
    """,
    # 2 — origem da fala: 'app' (página web) ou 'desktop' (atalho global, desktop/ditar.sh)
    """
    ALTER TABLE utterances ADD COLUMN source TEXT NOT NULL DEFAULT 'app';
    """,
]
