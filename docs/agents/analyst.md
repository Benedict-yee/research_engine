# Analyst Agent

## Role

Handles the ANALYSIS node.
Called by FastAPI after DATA_PROCESSING completes.

## Model

`MODEL_ANALYSIS` env var (default: sonnet — reasoning quality matters here)

---

## Inputs

DATA_PROCESSING output read from SQLite.

---

## Output (`data` field)

```json
{
  "insights": [
    {
      "title": "string",
      "description": "string",
      "supporting_data": ["string"],
      "confidence": 0.0
    }
  ],
  "patterns": ["string"],
  "anomalies": ["string"]
}
```

---

## Rules

- Every insight must reference `supporting_data` from the processed dataset
- Uncertainty must be expressed via `confidence` (0.0–1.0)
- No narrative prose — structured fields only
- Do NOT duplicate raw data; reference it by summary
