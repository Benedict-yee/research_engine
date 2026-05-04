# Data Processing Agent

## Role

Handles DATA_AGGREGATION and DATA_PROCESSING nodes.
Called by the FastAPI DAG engine after all WEB_SEARCH nodes complete.

## Model

- DATA_AGGREGATION: no LLM call — pure merge logic
- DATA_PROCESSING: `MODEL_DATA_PROCESSING` env var (default: haiku)

---

## DATA_AGGREGATION

**Inputs**: ALL WEB_SEARCH node outputs from SQLite (queried by `session_id`) — includes both Round-1 and Round-2 results; no filtering by round

**Output** (`data` field):

```json
{
  "sources": [
    {
      "node_id": "string",
      "keyword": "string",
      "result_count": 0
    }
  ],
  "merged_text": "string",
  "merged_tables": []
}
```

---

## DATA_PROCESSING

**Inputs**: DATA_AGGREGATION output from SQLite

**Output** (`data` field):

```json
{
  "transformations": [
    {
      "type": "cleaning | normalization | filtering | enrichment",
      "description": "string",
      "reasoning": "string",
      "before": "any",
      "after": "any"
    }
  ],
  "processed_data": {
    "text": "string",
    "tables": [
      {
        "name": "string",
        "columns": ["string"],
        "rows": [["any"]]
      }
    ]
  }
}
```

---

## Rules

- Every transformation MUST include `reasoning`, `before`, `after`
- Preserve original data; never discard without a logged transformation
- The FastAPI engine stores both raw (DATA_AGGREGATION) and processed (DATA_PROCESSING) outputs in SQLite for full auditability
