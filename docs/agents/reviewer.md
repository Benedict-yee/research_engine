# Reviewer Agent

## Role

Handles the REVIEW node.

## Model

`MODEL_REVIEW` env var (default: sonnet)
Called by FastAPI after REPORT_WRITING completes.
If it returns `REVISE`, FastAPI re-queues REPORT_WRITING with this output as feedback.

---

## Inputs

REPORT_WRITING output from SQLite.

---

## Output (`data` field)

```json
{
  "status": "APPROVED | REVISE",
  "issues": [
    {
      "type": "logic | hallucination | structure | citation",
      "description": "string",
      "severity": "low | medium | high"
    }
  ]
}
```

---

## FastAPI Loop Behavior

- `APPROVED` → DAG execution ends, session marked COMPLETED
- `REVISE` → FastAPI creates new `report_writing_N` and `review_N` nodes and re-executes
- Max retry limit is set in session config (default: 3); exceeding it marks session FAILED

---

## Rules

- Evaluate only; do NOT rewrite content
- Flag every unsupported claim, logical gap, and missing citation
- `issues` must be non-empty when `status == REVISE`
