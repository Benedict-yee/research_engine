# Abstract Agent

## Role

Handles three nodes: `ABSTRACT_GENERATION`, `ABSTRACT_REVISION`, `ABSTRACT_SEARCH_KEYWORDS`.

These nodes form the pivot point between Round-1 search and Round-2 search.
The abstract is confirmed by the user before the rest of the pipeline proceeds,
ensuring the final report is coherent and purposeful from start to finish.

## Model

- `ABSTRACT_GENERATION`: `MODEL_REPORT_WRITING` env var (default: sonnet) — high-quality draft
- `ABSTRACT_REVISION`: `MODEL_REPORT_WRITING` env var (default: sonnet) — revision requires same quality
- `ABSTRACT_SEARCH_KEYWORDS`: `MODEL_KEYWORD_EXTRACTION` env var (default: haiku) — lightweight extraction

---

## ABSTRACT_GENERATION

Runs after all Round-1 `WEB_SEARCH` nodes complete.
After successful execution, status is automatically set to `AWAITING_APPROVAL` (post-execution HITL).

**Inputs**:
- Session query (`sessions.query`)
- INPUT_ANALYSIS output
- All Round-1 WEB_SEARCH outputs (search findings)
- User file summaries (all intents)

**Output** (`data` field):

```json
{
  "title": "string",
  "introduction": "string",
  "focus_areas": [
    {
      "area": "string",
      "rationale": "string",
      "key_questions": ["string"]
    }
  ],
  "conclusion_outline": "string",
  "revision_count": 0
}
```

| Field | Description |
|-------|-------------|
| `introduction` | 주제의 중요성 및 이 리뷰의 범위 |
| `focus_areas` | 본론에서 다룰 핵심 주제 목록 (각 주제에 근거와 핵심 질문 포함) |
| `conclusion_outline` | 수집된 정보에서 도출된 예상 결론 및 전망 |
| `revision_count` | 수정 횟수 (초기값 0) |

**HITL flow after completion**:

```
# 승인
POST /sessions/{id}/nodes/abstract_generation/approve
Body: {}

# 수정 요청
POST /sessions/{id}/nodes/abstract_generation/approve
Body: { "params": { "revision_notes": "gene therapy 임상 결과 강조 필요" } }
```

---

## ABSTRACT_REVISION

Inserted dynamically by the `/approve` endpoint when `revision_notes` is provided.
The new node is named `abstract_revision_{n}` where n starts at 1.
After execution, also pauses at `AWAITING_APPROVAL` for user review.

**Inputs**:
- Latest `ABSTRACT_GENERATION` or `ABSTRACT_REVISION` output from SQLite
- `params.revision_notes`: user's revision request

**Output**: same schema as `ABSTRACT_GENERATION`, `revision_count` incremented by 1

**Side effects on DAG**:
- `ABSTRACT_SEARCH_KEYWORDS.depends_on` is updated to `[abstract_revision_n]`
- Previous abstract node is marked `COMPLETED`
- New revision node becomes ready immediately

---

## ABSTRACT_SEARCH_KEYWORDS

Runs after the abstract is confirmed (approved without revision notes).
Derives targeted Round-2 search queries from each `focus_area` in the confirmed abstract.

**Inputs**:
- Confirmed abstract output (latest `ABSTRACT_GENERATION` or `ABSTRACT_REVISION`)
- Round-1 keyword list (to avoid duplication)

**Output** (`data` field):

```json
{
  "keywords": [
    {
      "keyword": "string",
      "focus_area": "string",
      "intent": "string",
      "priority": "high | medium | low"
    }
  ]
}
```

After completion, `_sync_abstract_search_keywords()` in the executor updates all PENDING Round-2
`WEB_SEARCH` node params with the extracted keywords (identified by having "abstract" in their `depends_on`).

---

## Constraints

- Abstract content must be based **only** on Round-1 search findings and user input data — no hallucination
- Revision must faithfully incorporate **all** user revision requests
- `ABSTRACT_SEARCH_KEYWORDS` must not duplicate Round-1 keywords
