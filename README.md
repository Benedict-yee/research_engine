# Research Engine

Give it a topic and it searches the web and writes a report with citations.

A run has two rounds. The first round of searches ends in a short abstract, and
the run waits there until you approve it or edit it. The second round searches
again from the approved abstract, then analyses what it found, draws the charts
and writes the report. A separate review call reads the report and sends it back
with a list of problems. If it still doesn't pass after three reviews, the run
stops.

```
topic > keywords > web search > abstract > [you approve]
      > web search > analysis > charts > report > review
```

- Every step saves its output in SQLite, so you can open any step afterwards or
  rerun from it.
- A run stops when it goes over its cost limit (`MAX_COST_USD`, $1 by default)
  or its time limit (30 minutes).
- Reports export to Markdown, Word or PDF.

## Running it

You need Python 3.11 or later and [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env        # add an Anthropic or OpenAI key
uv sync
uv run python scripts/init_db.py
uv run uvicorn app.main:app --port 8000
```

The API docs are at http://localhost:8000/docs.

The web UI is a separate Next.js app:

```bash
cd frontend
npm install
npm run dev
```

Searching needs a Serper or Brave key (`SERPER_API_KEY`, `BRAVE_API_KEY`).
Without one the search step returns placeholder results. That is enough to watch
a run go through, but the report will be about nothing.

## Where things are

| Path | |
|---|---|
| `app/dag` | runs the steps, retries, cost and time limits |
| `app/agents` | one file per step |
| `app/routers` | HTTP API |
| `frontend` | web UI |
| `docs` | notes on the steps and stored formats, partly in Korean |
