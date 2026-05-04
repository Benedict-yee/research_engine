import os
import aiosqlite
from contextlib import asynccontextmanager

DB_PATH = os.getenv("SQLITE_PATH", "./data/research.db")

CREATE_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    id                  TEXT PRIMARY KEY,
    status              TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    query               TEXT,
    name                TEXT,
    failure_reason      TEXT,
    meta                TEXT
);

CREATE TABLE IF NOT EXISTS dag_nodes (
    id                  TEXT NOT NULL,
    session_id          TEXT NOT NULL REFERENCES sessions(id),
    node_type           TEXT NOT NULL,
    status              TEXT NOT NULL,
    depends_on          TEXT,
    requires_approval   INTEGER DEFAULT 0,
    model               TEXT,
    params              TEXT,
    version             INTEGER DEFAULT 1,
    retry_count         INTEGER DEFAULT 0,
    max_retries         INTEGER DEFAULT 2,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    PRIMARY KEY (id, session_id)
);

CREATE TABLE IF NOT EXISTS node_outputs (
    node_id             TEXT NOT NULL,
    session_id          TEXT NOT NULL REFERENCES sessions(id),
    node_type           TEXT NOT NULL,
    output              TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    PRIMARY KEY (node_id, session_id)
);

CREATE TABLE IF NOT EXISTS token_usage (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id          TEXT NOT NULL REFERENCES sessions(id),
    node_id             TEXT NOT NULL,
    model               TEXT NOT NULL,
    input_tokens        INTEGER NOT NULL,
    output_tokens       INTEGER NOT NULL,
    cost_usd            REAL NOT NULL,
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS session_files (
    id                  TEXT PRIMARY KEY,
    session_id          TEXT NOT NULL REFERENCES sessions(id),
    filename            TEXT NOT NULL,
    format              TEXT NOT NULL,
    intent              TEXT NOT NULL,
    user_comment        TEXT,
    raw_content         TEXT,
    summary             TEXT,
    original_length     INTEGER,
    summary_length      INTEGER,
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS session_templates (
    id                  TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    description         TEXT,
    dag_definition      TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_node_outputs_session   ON node_outputs(session_id);
CREATE INDEX IF NOT EXISTS idx_node_outputs_cache     ON node_outputs(node_type, created_at);
CREATE INDEX IF NOT EXISTS idx_token_usage_session    ON token_usage(session_id);
CREATE INDEX IF NOT EXISTS idx_dag_nodes_session      ON dag_nodes(session_id, status);
CREATE INDEX IF NOT EXISTS idx_session_files_session  ON session_files(session_id, intent);
"""


MIGRATIONS = [
    # 001 — add sessions.name column
    "ALTER TABLE sessions ADD COLUMN name TEXT",
]


async def init_db():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(CREATE_SQL)
        await db.commit()
        await _run_migrations(db)


async def _run_migrations(db: aiosqlite.Connection):
    # migration history table
    await db.execute(
        "CREATE TABLE IF NOT EXISTS _migrations (id INTEGER PRIMARY KEY, sql TEXT NOT NULL)"
    )
    await db.commit()

    cursor = await db.execute("SELECT sql FROM _migrations")
    applied = {row[0] for row in await cursor.fetchall()}

    for sql in MIGRATIONS:
        if sql in applied:
            continue
        try:
            await db.execute(sql)
            await db.execute("INSERT INTO _migrations (sql) VALUES (?)", (sql,))
            await db.commit()
        except Exception:
            # ignore errors (e.g. column already exists) but still record in history
            await db.execute("INSERT OR IGNORE INTO _migrations (sql) VALUES (?)", (sql,))
            await db.commit()


@asynccontextmanager
async def get_db():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        yield db
