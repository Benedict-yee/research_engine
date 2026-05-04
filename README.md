# Research Engine

An AI-powered research pipeline built on FastAPI. Given a topic, it runs a multi-stage DAG — web search, abstract drafting, analysis, visualization, and final report — with human-in-the-loop review at key stages.

## Architecture

```
INPUT_ANALYSIS
    → KEYWORD_EXTRACTION
        → WEB_SEARCH × N          (parallel, Round 1)
            → ABSTRACT_GENERATION  ← human review / edit
                → ABSTRACT_SEARCH_KEYWORDS
                    → WEB_SEARCH × M   (parallel, Round 2)
                        → DATA_AGGREGATION
                            → DATA_PROCESSING → ANALYSIS → VISUALIZATION
                                → REPORT_WRITING
                                    → REVIEW  (loops until APPROVED)
```

State is persisted to SQLite after every node. The frontend is optional — the backend runs fully headless.

## Stack

- **Backend**: FastAPI + SQLite (`aiosqlite`)
- **LLM**: Anthropic Claude or OpenAI GPT (switchable via env var)
- **Export**: PDF, DOCX, Markdown
- **Frontend**: Next.js + CopilotKit (optional)
- **Package manager**: uv

## Setup

```bash
# 1. Copy env and fill in your API key(s)
cp .env.example .env

# 2. Install dependencies
uv sync

# 3. Initialize the database
uv run python scripts/init_db.py

# 4. Start the server
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

API docs available at `http://localhost:8000/docs`.

## Environment Variables

See `.env.example` for the full list. Minimum required:

```env
LLM_PROVIDER=anthropic        # or openai
ANTHROPIC_API_KEY=sk-ant-...  # required if using anthropic
OPENAI_API_KEY=sk-...         # required if using openai
```

For real web search, provide at least one of:

```env
SERPER_API_KEY=...   # Serper (Google) — 2,500 free queries
BRAVE_API_KEY=...    # Brave Search — 2,000 free queries/month
```

Without these, the pipeline uses mock search results.

## Key API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/sessions` | Create a new research session |
| POST | `/sessions/{id}/dag` | Submit DAG for validation |
| POST | `/sessions/{id}/run` | Start async DAG execution |
| GET | `/sessions/{id}/status` | Poll session + node statuses |
| POST | `/sessions/{id}/nodes/{node_id}/approve` | Resume a paused HITL node |
| GET | `/sessions/{id}/export?format=pdf` | Download final report |
| WS | `/sessions/{id}/stream` | Stream node completion events |

## Frontend (optional)

```bash
cd frontend
npm install
npm run dev   # http://localhost:3000
```

## Development

```bash
# Run tests
uv run pytest

# Run a single test
uv run pytest tests/test_dag.py::test_validation -v

# Add a dependency
uv add <package>
```

## Docs

| Path | Description |
|------|-------------|
| `docs/system/orchestration.md` | DAG lifecycle, HITL, parallel execution |
| `docs/schema/intermediate_outputs.md` | SQLite schema and node output contracts |
| `docs/workflow/report_generation.md` | End-to-end API flow and export |
| `docs/agents/` | Per-agent input/output schemas |
| `docs/frontend/` | UI component structure and CopilotKit integration |
