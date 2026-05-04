# Report Generation Workflow

## API Flow

### 1. Create Session (직접 생성 또는 템플릿 기반)

파일마다 `intent`와 `comment`를 지정한다. DAG 시작 전에 FastAPI가 파일을 파싱하고
인텐트 기반 LLM 요약을 수행해 `session_files`에 저장한다.

```
# 직접 생성
POST /sessions
Body:
{
  "query": "...",
  "files": [
    {
      "filename": "2023_report.pdf",
      "content_base64": "...",
      "intent": "FORMAT_REFERENCE",
      "comment": "작년 보고서 — 섹션 구조와 시각화 스타일 참고"
    },
    {
      "filename": "market_data.csv",
      "content_base64": "...",
      "intent": "DATA_SOURCE",
      "comment": "Q1-Q3 시장 점유율 수치, 분석에 포함"
    }
  ]
}

# 템플릿 기반 생성
POST /sessions?template_id=abc123
Body: { "query": "...", "files": [...] }

→ Returns: { "session_id": "uuid", "files_processed": 2 }
```

SQLite: `INSERT INTO sessions` → 파일별 파싱+요약 → `INSERT INTO session_files`

### 2. Build & Submit DAG

FastAPI auto-generates the DAG. Client may inspect before execution.

```
POST /sessions/{id}/dag
Body: { "nodes": [...] }
→ Returns: { "valid": true, "node_count": 10 }
```

SQLite: `INSERT INTO dag_nodes` (all nodes, `status=PENDING`)

### 3. Run DAG

```
POST /sessions/{id}/run
→ 202 Accepted
```

FastAPI starts async DAG execution. Client subscribes to WebSocket or polls status.

### 4. Stream Progress (CopilotKit UI)

```
WS /sessions/{id}/stream
← { "event": "node_started",            "node_id": "...", "node_type": "..." }
← { "event": "node_awaiting_approval",  "node_id": "...", "output": {...} }
← { "event": "node_completed",          "node_id": "...", "output": {...} }
← { "event": "node_failed",             "node_id": "...", "error": "..." }
← { "event": "session_completed",       "session_id": "..." }
```

### 5. Abstract 확인 및 수정 (필수 HITL)

`ABSTRACT_GENERATION` 노드가 완료되면 자동으로 `AWAITING_APPROVAL` 상태가 된다.
유저는 초록 내용을 확인하고 승인 또는 수정을 요청한다.

```
# 초록 내용 조회
GET /sessions/{id}/nodes/abstract_generation
→ Returns:
{
  "data": {
    "title": "string",
    "introduction": "string",          ← 주제 중요성 + 리뷰 범위
    "focus_areas": [
      { "area": "string", "rationale": "string", "key_questions": ["string"] }
    ],                                 ← 본론에서 다룰 핵심 주제들
    "conclusion_outline": "string",    ← 예상 결론 및 전망
    "revision_count": 0
  }
}

# 초록 승인 (만족 시)
POST /sessions/{id}/nodes/abstract_generation/approve
Body: {}
→ DAG resumes: ABSTRACT_SEARCH_KEYWORDS → Round-2 WEB_SEARCH → ...

# 초록 수정 요청 (마음에 안 들 때)
POST /sessions/{id}/nodes/abstract_generation/approve
Body: { "params": { "revision_notes": "gene therapy 최신 임상 결과에 더 집중해줘" } }
→ ABSTRACT_REVISION_1 노드 자동 삽입, 수정 후 다시 AWAITING_APPROVAL
→ 만족할 때까지 반복 가능
```

수정 루프가 완료되면 확정 초록 기반으로 Round-2 검색 및 보고서 작성이 진행된다.

### 6. Human-in-the-Loop (기타 노드, optional)

`requires_approval=true`로 설정된 노드에서 발생하는 HITL (사전 실행 게이트):

```
POST /sessions/{id}/nodes/{node_id}/approve
Body: { "params": { "override_key": "value" } }  ← optional overrides
→ Downstream nodes unblocked
```

### 7. Partial Re-run (optional)

Re-execute any node with different params without restarting the session:

```
POST /sessions/{id}/nodes/{node_id}/rerun
Body: { "params": { "override_key": "value" } }
→ Returns: { "new_node_id": "analysis_2" }
```

### 8. Fetch Outputs

```
GET /sessions/{id}/nodes/{node_id}
→ Returns node_output JSON

GET /sessions/{id}/token_usage
→ Returns { "total_input_tokens": 0, "total_output_tokens": 0, "total_cost_usd": 0.0 }
```

### 9. Export Final Report

Only available after session `status = COMPLETED`.

```
GET /sessions/{id}/export?format=pdf
GET /sessions/{id}/export?format=docx
GET /sessions/{id}/export?format=markdown
→ Returns file as streaming download
```

Files are saved to `EXPORT_OUTPUT_DIR` and re-served on repeat requests.

---

## 전체 DAG 실행 순서

```
INPUT_ANALYSIS
    → KEYWORD_EXTRACTION  (학술·기관·뉴스 타겟 검색어 생성)
        → WEB_SEARCH ×3  (Round 1: 신뢰도 높은 소스 병렬 검색)
            → ABSTRACT_GENERATION  ← AWAITING_APPROVAL (유저 초록 확인)
                 수정 시: ABSTRACT_REVISION ×n  (루프)
                → ABSTRACT_SEARCH_KEYWORDS  (초록 focus_areas 기반 추가 쿼리)
                    → WEB_SEARCH ×2  (Round 2: 초록 기반 심화 검색)
                        → DATA_AGGREGATION  (Round 1 + Round 2 전체 병합)
                            → DATA_PROCESSING → ANALYSIS → VISUALIZATION
                                → REPORT_WRITING  (확정 초록 구조 준수)
                                    → REVIEW  (REVISE 시 루프)
```

---

## REVIEW Loop

```
REPORT_WRITING → REVIEW
    if status == "REVISE":
        new node: report_writing_2 (depends_on: [review_1])
        params.reviewer_feedback injected from review_1 output
        new node: review_2
    repeat until APPROVED or MAX_REVIEW_RETRIES exceeded
```

All retry nodes are separate rows in `dag_nodes` and `node_outputs`.

---

## Session Templates

```
# 현재 세션을 템플릿으로 저장
POST /templates
Body: { "name": "Research Template v1", "description": "...", "session_id": "uuid" }
→ Returns: { "template_id": "..." }

# 템플릿 목록 조회
GET /templates
→ Returns: [{ "id": "...", "name": "...", "description": "...", "created_at": "..." }]

# 템플릿으로 새 세션 생성
POST /sessions?template_id=abc123
Body: { "query": "새 주제", "files": [...] }
```

---

## CopilotKit Integration Points

| UI Component | API |
|---|---|
| Session sidebar | `GET /sessions` |
| DAG roadmap panel | `GET /sessions/{id}/status` |
| Node output cards | `GET /sessions/{id}/nodes/{node_id}` |
| Abstract review panel | `GET /sessions/{id}/nodes/abstract_generation` (또는 `abstract_revision_n`) |
| Abstract approve/revise | `POST /sessions/{id}/nodes/{node_id}/approve` (body에 `revision_notes` 포함 가능) |
| Visualization images | `GET /static/viz/{session_id}_{chart_id}.png` |
| General approval prompts | `POST /sessions/{id}/nodes/{node_id}/approve` |
| Live progress | `WS /sessions/{id}/stream` |
| Token/cost panel | `GET /sessions/{id}/token_usage` |
| Export buttons | `GET /sessions/{id}/export?format=...` |
| Template picker | `GET /templates` |

The UI layer is read-only with respect to SQLite — all writes go through FastAPI endpoints.
