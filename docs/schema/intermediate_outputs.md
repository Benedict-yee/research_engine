# SQLite State Schema

## Purpose

SQLite is the single source of truth for all session state and node outputs.
The FastAPI engine reads from and writes to these tables exclusively.
Database path is set via `SQLITE_PATH` env var (default: `./data/research.db`).

---

## Tables

### `sessions`

```sql
CREATE TABLE sessions (
    id                  TEXT PRIMARY KEY,
    status              TEXT NOT NULL,  -- PENDING | RUNNING | COMPLETED | FAILED
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    query               TEXT,
    failure_reason      TEXT,           -- BUDGET_EXCEEDED | TIMEOUT | NODE_FAILED | null
    meta                TEXT            -- JSON: { "max_cost_usd": float, "timeout_minutes": int }
);
```

### `dag_nodes`

```sql
CREATE TABLE dag_nodes (
    id                  TEXT NOT NULL,
    session_id          TEXT NOT NULL REFERENCES sessions(id),
    node_type           TEXT NOT NULL,
    status              TEXT NOT NULL,  -- PENDING | RUNNING | AWAITING_APPROVAL | COMPLETED | FAILED
    depends_on          TEXT,           -- JSON array of node IDs
    requires_approval   INTEGER DEFAULT 0,  -- 1 = pre-execution gate: pause BEFORE agent runs; set COMPLETED via /approve to unblock downstream
    model               TEXT,           -- overrides MODEL_<NODE_TYPE> env var if set
    params              TEXT,           -- JSON blob (includes reviewer_feedback on retries)
    version             INTEGER DEFAULT 1,  -- increments on partial re-run
    retry_count         INTEGER DEFAULT 0,  -- current automatic retry attempt
    max_retries         INTEGER DEFAULT 2,  -- overrides NODE_MAX_RETRIES env var if set
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL,
    PRIMARY KEY (id, session_id)
);
```

### `node_outputs`

```sql
CREATE TABLE node_outputs (
    node_id             TEXT NOT NULL,
    session_id          TEXT NOT NULL REFERENCES sessions(id),
    node_type           TEXT NOT NULL,  -- denormalized for cache queries
    output              TEXT NOT NULL,  -- JSON blob matching agent output schema
    created_at          TEXT NOT NULL,
    PRIMARY KEY (node_id, session_id)
);
```

### `token_usage`

```sql
CREATE TABLE token_usage (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id          TEXT NOT NULL REFERENCES sessions(id),
    node_id             TEXT NOT NULL,
    model               TEXT NOT NULL,
    input_tokens        INTEGER NOT NULL,
    output_tokens       INTEGER NOT NULL,
    cost_usd            REAL NOT NULL,  -- computed at write time
    created_at          TEXT NOT NULL
);
```

### `session_files`

```sql
CREATE TABLE session_files (
    id                  TEXT PRIMARY KEY,
    session_id          TEXT NOT NULL REFERENCES sessions(id),
    filename            TEXT NOT NULL,
    format              TEXT NOT NULL,  -- pdf | docx | csv | txt
    intent              TEXT NOT NULL,  -- FORMAT_REFERENCE | CONTENT_INCLUDE | DATA_SOURCE | BACKGROUND_CONTEXT
    user_comment        TEXT,           -- 사용자가 업로드 시 입력한 자유 형식 메모
    raw_content         TEXT,           -- 파싱된 원문 (컨텍스트 투입 금지)
    summary             TEXT,           -- JSON: 인텐트 기반 LLM 요약 결과 (컨텍스트 투입용)
    original_length     INTEGER,        -- raw_content 글자 수
    summary_length      INTEGER,        -- summary 글자 수
    created_at          TEXT NOT NULL
);
```

### `session_templates`

```sql
CREATE TABLE session_templates (
    id                  TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    description         TEXT,
    dag_definition      TEXT NOT NULL,  -- JSON: the full DAG nodes array
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);
```

---

## Node Output Envelope

Every node writes a JSON object with this envelope:

```json
{
  "node_id": "string",
  "node_type": "NODE_TYPE",
  "status": "SUCCESS | FAILED",
  "timestamp": "ISO8601",
  "data": {},
  "meta": {
    "duration_ms": 0,
    "model": "string",
    "input_tokens": 0,
    "output_tokens": 0,
    "cost_usd": 0.0,
    "cache_hit": false,
    "retry_count": 0
  }
}
```

`meta.cache_hit = true` when the output was served from the WEB_SEARCH cache.
`meta.retry_count` reflects how many automatic retries occurred before success.

---

## State Access Pattern

- **Write**: Only the FastAPI node executor writes to `node_outputs` and `dag_nodes`
- **Read (backend)**: Each node reads inputs via `SELECT output FROM node_outputs WHERE node_id = ?`
- **Read (UI)**: CopilotKit polls `GET /sessions/{id}/nodes/{node_id}`
- **Budget check**: `SELECT SUM(cost_usd) FROM token_usage WHERE session_id = ?`
- **Cache lookup**: query `node_outputs` by `node_type = 'WEB_SEARCH'` and `created_at` window
- **File summary read**: `SELECT summary FROM session_files WHERE session_id = ? AND intent IN (?)`
  — 각 노드는 자신에게 필요한 인텐트만 필터링해 읽는다. `raw_content`는 읽지 않는다.

---

## Append-Only Rule

`node_outputs` rows are never updated. On partial re-run, a new node is created
with a versioned ID (e.g., `report_writing_2`) and a new row is inserted.
Previous versions remain queryable for audit and comparison.

---

## Recommended Indexes

```sql
CREATE INDEX idx_node_outputs_session   ON node_outputs(session_id);
CREATE INDEX idx_node_outputs_cache     ON node_outputs(node_type, created_at);
CREATE INDEX idx_token_usage_session    ON token_usage(session_id);
CREATE INDEX idx_dag_nodes_session      ON dag_nodes(session_id, status);
CREATE INDEX idx_session_files_session  ON session_files(session_id, intent);
```
