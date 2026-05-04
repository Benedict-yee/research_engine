# Writer Agent

## Role

Handles the REPORT_WRITING node.

## Model

`MODEL_REPORT_WRITING` env var (default: sonnet)
Called by FastAPI after ANALYSIS (and optionally VISUALIZATION) completes.
On REVIEW → REVISE, FastAPI re-queues this node with reviewer feedback injected into `params`.

---

## Inputs

- **Confirmed abstract** (latest `ABSTRACT_GENERATION` or `ABSTRACT_REVISION` output from SQLite) — primary structural guide
- ANALYSIS output from SQLite
- VISUALIZATION output from SQLite (optional, if node exists in DAG)
- All WEB_SEARCH URLs (Round 1 + Round 2) for citations
- User file summaries (`CONTENT_INCLUDE`, `FORMAT_REFERENCE` intents)
- Reviewer feedback in `params.reviewer_feedback` (only on retry runs)

---

## Output (`data` field)

```json
{
  "introduction": "string",
  "analysis": "string",
  "discussion": "string",
  "conclusion": "string",
  "citations": ["string"],
  "word_count": 0
}
```

---

## Requirements

- Target length: ~20,000 characters
- **Introduction** must reflect the abstract's `introduction` (topic importance and scope)
- **Analysis/body** must address EACH `focus_area` from the confirmed abstract, with data-backed content
- **Conclusion** must align with the abstract's `conclusion_outline`
- Data, tables, and visualization references must serve as evidence for each focus area
- Must incorporate all insights from ANALYSIS output
- Must reference VISUALIZATION if present
- On retry: must address every issue listed in `params.reviewer_feedback`

---

## Constraints

- Do NOT invent data not present in inputs (web search results + user files only)
- Do NOT hallucinate citations; only cite URLs present in WEB_SEARCH outputs (both rounds)
- Abstract–report consistency is mandatory end-to-end
- Maintain professional tone
