# Researcher Agent

## Role

Handles INPUT_ANALYSIS, KEYWORD_EXTRACTION, and WEB_SEARCH nodes.
Called by the FastAPI DAG engine as an async function.
Outputs are validated then written to SQLite `node_outputs`.

## Model

- INPUT_ANALYSIS: `MODEL_INPUT_ANALYSIS` env var (default: haiku)
- KEYWORD_EXTRACTION: `MODEL_KEYWORD_EXTRACTION` env var (default: haiku)
- WEB_SEARCH: no LLM call — result normalization only

---

## INPUT_ANALYSIS

**Inputs**: session query + 파일 요약 목록 (from `sessions.query` + `session_files.summary`)

파일 원문(`raw_content`)은 컨텍스트에 포함하지 않는다.
모든 파일 인텐트의 요약을 포함하되 인텐트 레이블을 함께 전달해 LLM이 각 파일의 역할을 인지하게 한다:

```json
"file_summaries": [
  {
    "file_id": "string",
    "filename": "string",
    "intent": "FORMAT_REFERENCE | CONTENT_INCLUDE | DATA_SOURCE | BACKGROUND_CONTEXT",
    "user_comment": "string",
    "summary": {}
  }
]
```

**Output** (`data` field):

```json
{
  "query_summary": "string",
  "user_intent": "string",
  "input_data_types": ["text", "table", "pdf", "image"],
  "detected_topics": ["string"],
  "data_characteristics": {
    "has_structured_data": true,
    "has_unstructured_data": true,
    "estimated_complexity": "low | medium | high"
  },
  "missing_information": ["string"],
  "file_roles": [
    {
      "file_id": "string",
      "intent": "string",
      "relevance": "high | medium | low",
      "usage_note": "string"
    }
  ]
}
```

---

## KEYWORD_EXTRACTION

**Inputs**: INPUT_ANALYSIS output from SQLite

**Requirements**: minimum 3 queries, each covering a distinct aspect of the topic and targeting reputable sources:
- (1) Academic/clinical: include terms like `systematic review`, `meta-analysis`, `clinical trial`, or relevant journal names
- (2) Institutional/regulatory: include `WHO`, `NIH`, `FDA`, `government report`, or agency names
- (3) Recent breakthroughs: include `latest research`, `breakthrough`, `advancement`, or year-based recency terms

Outputs feed Round-1 WEB_SEARCH nodes only. Round-2 queries are derived later by `ABSTRACT_SEARCH_KEYWORDS`.

**Output** (`data` field):

```json
{
  "keywords": [
    {
      "keyword": "string",
      "intent": "string",
      "priority": "high | medium | low"
    }
  ]
}
```

---

## WEB_SEARCH

**Inputs**: one keyword from KEYWORD_EXTRACTION output

**Execution**: FastAPI spawns one async task per keyword via `asyncio.gather`

**Output** (`data` field):

```json
{
  "keyword": "string",
  "results": [
    {
      "title": "string",
      "summary": "string",
      "url": "string",
      "source_type": "news | blog | academic | official",
      "confidence": 0.0
    }
  ]
}
```

---

## Constraints

- Output only valid JSON matching the schemas above
- Do NOT perform analysis or generate insights
- Focus on structured extraction only
