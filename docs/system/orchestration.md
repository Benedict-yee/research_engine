# Orchestration: FastAPI DAG Engine

## Role

FastAPI is the central execution engine. It:
- Accepts a session request and builds a DAG
- Validates the DAG before execution starts
- Executes nodes in dependency order (parallel where defined)
- Persists every node output to SQLite
- Supports human-in-the-loop pauses, partial re-runs, retry/backoff, model routing, search caching, session templates, and report export

---

## API Endpoints

### Session & DAG

| Method | Path | Description |
|--------|------|-------------|
| POST | `/sessions` | Create session, returns `session_id` |
| POST | `/sessions/{id}/dag` | Submit DAG for validation |
| POST | `/sessions/{id}/run` | Start async DAG execution (202 Accepted) |
| GET | `/sessions/{id}/status` | Poll overall session + node statuses |
| GET | `/sessions/{id}/nodes/{node_id}` | Fetch single node output from SQLite |
| GET | `/sessions/{id}/token_usage` | Token count + estimated cost |
| WebSocket | `/sessions/{id}/stream` | Stream node completion events to UI |

### Human-in-the-Loop

| Method | Path | Description |
|--------|------|-------------|
| POST | `/sessions/{id}/nodes/{node_id}/approve` | Resume a paused node (optionally with param overrides) |

### Partial Re-run

| Method | Path | Description |
|--------|------|-------------|
| POST | `/sessions/{id}/nodes/{node_id}/rerun` | Re-execute a node with overridden params |

### Export

| Method | Path | Description |
|--------|------|-------------|
| GET | `/sessions/{id}/export?format=pdf` | Download final report as PDF |
| GET | `/sessions/{id}/export?format=docx` | Download final report as DOCX |
| GET | `/sessions/{id}/export?format=markdown` | Download final report as Markdown |

### Session Templates

| Method | Path | Description |
|--------|------|-------------|
| POST | `/templates` | Save current session DAG as a reusable template |
| GET | `/templates` | List all saved templates |
| GET | `/templates/{template_id}` | Fetch a template's DAG definition |
| DELETE | `/templates/{template_id}` | Delete a template |
| POST | `/sessions?template_id={id}` | Create a new session from a template |

---

## DAG Lifecycle

### 1. DAG Validation (before execution)

Reject if:
- Any mandatory node is missing (`INPUT_ANALYSIS`, `KEYWORD_EXTRACTION`, `ABSTRACT_GENERATION`, `ABSTRACT_SEARCH_KEYWORDS`, `DATA_AGGREGATION`, `DATA_PROCESSING`, `ANALYSIS`, `REPORT_WRITING`, `REVIEW`)
- A cycle exists in the graph
- Node IDs are not unique
- No WEB_SEARCH nodes present

### 2. Execution Loop

```python
async def run_dag(session_id, dag):
    ready = get_nodes_with_no_pending_deps(dag)
    while ready:
        await asyncio.gather(*[execute_node(n) for n in ready])
        mark_completed(ready)
        ready = get_newly_ready_nodes(dag)
```

### 3. Node Execution

Each node:
1. Load inputs from SQLite
2. Select model: `os.getenv(f"MODEL_{node_type}", os.getenv("DEFAULT_MODEL"))`
3. Check budget: `SELECT SUM(cost_usd) FROM token_usage WHERE session_id = ?`; abort if > `MAX_COST_USD`
4. If `requires_approval=True` (pre-execution gate): set status `AWAITING_APPROVAL`, emit WebSocket event, halt without running agent
5. Execute agent with retry/backoff on transient failure
6. Write to `node_outputs`
7. If node is `ABSTRACT_GENERATION` or `ABSTRACT_REVISION`: set status `AWAITING_APPROVAL` (post-execution HITL), emit WebSocket event, halt
8. Otherwise: update `dag_nodes.status = COMPLETED`

---

## Feature: Human-in-the-Loop Checkpoints

### Pre-execution gate (`requires_approval = true`)

Any node can be marked `requires_approval = 1` in the DAG definition. The node pauses before the agent runs.

1. Node becomes ready (deps complete) → status set to `AWAITING_APPROVAL` immediately (agent not yet called)
2. FastAPI emits `{ "event": "node_awaiting_approval", "node_id": "..." }` over WebSocket
3. `POST /sessions/{id}/nodes/{node_id}/approve` with optional `params.override`
4. Status updated to `COMPLETED`; downstream nodes unblocked (gate nodes have no agent logic — approval IS the execution)

### Abstract post-execution review (built-in)

`ABSTRACT_GENERATION` and `ABSTRACT_REVISION` nodes always pause after execution for user review. The abstract output is written to SQLite before pausing.

**Approve (satisfied with abstract):**
```
POST /sessions/{id}/nodes/abstract_generation/approve
Body: {}
→ Marks COMPLETED, DAG continues to ABSTRACT_SEARCH_KEYWORDS
```

**Request revision:**
```
POST /sessions/{id}/nodes/abstract_generation/approve
Body: { "params": { "revision_notes": "focus more on clinical trials" } }
→ Inserts ABSTRACT_REVISION_n node
→ Updates ABSTRACT_SEARCH_KEYWORDS depends_on to [abstract_revision_n]
→ Marks current node COMPLETED; revision node runs and pauses again
```

Revision loop can repeat indefinitely until the user approves without `revision_notes`.

---

## Feature: Partial Re-run

```
POST /sessions/{id}/nodes/{node_id}/rerun
Body: { "params": { "override_key": "value" } }
```

**Behavior:**
- New `dag_nodes` row inserted with versioned ID (e.g., `analysis_2`)
- New `node_outputs` row written on completion
- All downstream nodes re-queued with new output as their input
- Previous outputs remain in SQLite for audit

---

## Feature: Retry with Exponential Backoff

Applied automatically on transient node failures (network errors, rate limits).

```python
async def execute_with_retry(node):
    max_retries = int(os.getenv("NODE_MAX_RETRIES", 2))
    base = float(os.getenv("NODE_RETRY_BACKOFF_BASE", 1))
    for attempt in range(max_retries + 1):
        try:
            return await run_agent(node)
        except TransientError:
            if attempt == max_retries:
                raise
            await asyncio.sleep(base * (2 ** attempt))  # 1s → 2s → 4s
```

Transient errors: HTTP 429 (rate limit), HTTP 5xx, network timeout.
Non-transient errors (validation failure, budget exceeded): fail immediately, no retry.

---

## Feature: Multi-Model Routing

Each node selects its model at runtime via environment variables:

```python
def get_llm_client(node_type: str):
    model = os.getenv(f"MODEL_{node_type}", os.getenv("DEFAULT_MODEL"))
    if os.getenv("LLM_PROVIDER", "anthropic") == "openai":
        return OpenAI(api_key=os.getenv("OPENAI_API_KEY")), model
    return Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY")), model
```

**Recommended mapping:**

| Node | Anthropic | OpenAI |
|------|-----------|--------|
| INPUT_ANALYSIS | haiku | gpt-4o-mini |
| KEYWORD_EXTRACTION | haiku | gpt-4o-mini |
| ABSTRACT_GENERATION | sonnet | gpt-4o |
| ABSTRACT_REVISION | sonnet | gpt-4o |
| ABSTRACT_SEARCH_KEYWORDS | haiku | gpt-4o-mini |
| DATA_PROCESSING | haiku | gpt-4o-mini |
| VISUALIZATION | haiku | gpt-4o-mini |
| ANALYSIS | sonnet | gpt-4o |
| REPORT_WRITING | sonnet | gpt-4o |
| REVIEW | sonnet | gpt-4o |

---

## Feature: Web Search Caching

Before executing a WEB_SEARCH node, query SQLite for a recent cached result:

```sql
SELECT output FROM node_outputs
WHERE node_type = 'WEB_SEARCH'
  AND json_extract(output, '$.data.keyword') = :keyword
  AND created_at > datetime('now', '-' || :ttl_hours || ' hours')
ORDER BY created_at DESC
LIMIT 1
```

Cache hit: copy as current node output, set `meta.cache_hit = true`, skip LLM + web request.
TTL controlled by `WEB_SEARCH_CACHE_TTL_HOURS`.

---

## Feature: Report Export

After a session reaches `COMPLETED`, generate a downloadable file from the REPORT_WRITING output.

```
GET /sessions/{id}/export?format=pdf|docx|markdown
```

- `pdf` — rendered via `weasyprint` or `reportlab`
- `docx` — rendered via `python-docx`
- `markdown` — direct serialization of report JSON fields

Files are saved to `VIZ_OUTPUT_DIR/../` (controlled by `EXPORT_OUTPUT_DIR`) and served as streaming responses.
Only available when session `status = COMPLETED`.

---

## Feature: Session Templates

Save a validated DAG definition for reuse.

```
POST /templates
Body: { "name": "string", "description": "string", "session_id": "uuid" }
→ Saves the DAG from that session as a template
```

```
POST /sessions?template_id={id}
Body: { "query": "...", "files": [...] }
→ Creates a new session pre-loaded with the template's DAG
```

Stored in `session_templates` table. See `docs/schema/intermediate_outputs.md`.

---

## Parallel Execution

WEB_SEARCH nodes are the only fully parallel nodes (both rounds), bounded by `MAX_PARALLEL_SEARCHES`.

```python
semaphore = asyncio.Semaphore(int(os.getenv("MAX_PARALLEL_SEARCHES", 5)))

async def bounded_search(node):
    async with semaphore:
        return await execute_with_retry(node)

results = await asyncio.gather(*[bounded_search(n) for n in search_nodes])
```

### Two-Round Execution

| Phase | Trigger | Nodes |
|-------|---------|-------|
| Round 1 | After `KEYWORD_EXTRACTION` | `web_search_1`, `web_search_2`, `web_search_3` |
| Round 2 | After abstract confirmed + `ABSTRACT_SEARCH_KEYWORDS` | `web_search_r2_1`, `web_search_r2_2` |

Distinguishing round-1 vs round-2 at runtime (by `depends_on` content):
- **Round-1**: no "abstract" in any dep ID → synced by `_sync_web_search_keywords`
- **Round-2**: "abstract" in a dep ID → synced by `_sync_abstract_search_keywords`

`DATA_AGGREGATION` reads ALL `WEB_SEARCH` outputs from the session regardless of round.

---

## Error Handling

| Condition | Behavior |
|-----------|----------|
| Transient node failure | Retry up to `NODE_MAX_RETRIES` with backoff |
| Permanent node failure | Set `dag_nodes.status = FAILED`, halt downstream nodes |
| REVIEW → REVISE | Re-queue REPORT_WRITING (not a failure); max `MAX_REVIEW_RETRIES` |
| Budget exceeded | Set session `failure_reason = BUDGET_EXCEEDED`, status = `FAILED` |
| Session timeout | Set session `failure_reason = TIMEOUT`, status = `FAILED` |
| Export on incomplete session | Return 409 Conflict |
| Abstract approve with revision_notes | Insert ABSTRACT_REVISION node; not a failure |
