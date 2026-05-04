# File Ingestion Tool

## Overview

파일 업로드는 두 단계로 처리된다. DAG 실행 전에 완료된다.

```
[업로드된 파일]
    → 1. 텍스트/테이블 추출 (format parsing)
    → 2. 인텐트 기반 요약 (LLM summarization)
    → session_files 테이블에 저장
    → DAG의 각 노드는 raw content가 아닌 summary를 컨텍스트로 사용
```

---

## 파일 인텐트 (File Intent)

파일을 업로드할 때 사용자는 각 파일에 **인텐트**와 **코멘트**를 지정한다.

| Intent | 의미 | 요약 전략 |
|--------|------|---------|
| `FORMAT_REFERENCE` | 이 보고서의 구성/형식/문체를 참고용으로만 사용 | 섹션 구조, 헤딩, 문체, 포맷 규칙만 추출. 내용은 버림 |
| `CONTENT_INCLUDE` | 이 파일의 내용을 이번 보고서에 직접 포함 | 핵심 주장, 데이터 포인트, 결론을 압축 추출 |
| `DATA_SOURCE` | 분석에 사용할 데이터 (표, 수치, 통계) | 테이블, 수치, 통계 수치만 구조화하여 추출 |
| `BACKGROUND_CONTEXT` | 배경 지식으로만 사용, 직접 인용 불필요 | 핵심 개념, 주요 사실, 관련 엔티티만 압축 추출 |

`user_comment`는 인텐트를 보완하는 자유 형식 메모다.
예: `"2023 연간 보고서 — 3장 분량 제한과 시각화 스타일 참고"`

---

## API: 파일 업로드

`POST /sessions` body에 파일과 함께 인텐트/코멘트를 포함한다.

```json
{
  "query": "...",
  "files": [
    {
      "filename": "2023_annual_report.pdf",
      "content_base64": "...",
      "intent": "FORMAT_REFERENCE",
      "comment": "작년 보고서 — 섹션 구조와 시각화 스타일 참고"
    },
    {
      "filename": "market_data.csv",
      "content_base64": "...",
      "intent": "DATA_SOURCE",
      "comment": "Q1-Q3 시장 점유율 데이터, 분석에 포함"
    },
    {
      "filename": "competitor_analysis.docx",
      "content_base64": "...",
      "intent": "CONTENT_INCLUDE",
      "comment": "경쟁사 분석 내용을 이번 보고서 3장에 통합"
    }
  ]
}
```

---

## 지원 포맷

| 카테고리 | 확장자 | 추출 방식 |
|---------|--------|---------|
| 문서 | `.pdf` | `pdfplumber` 텍스트 추출 |
| 문서 | `.docx`, `.doc` | `python-docx` 단락 추출 |
| 문서 | `.txt`, `.md` | UTF-8 디코딩 |
| 데이터 | `.csv` | `pandas` → JSON records |
| 데이터 | `.xlsx`, `.xls` | `pandas` + `openpyxl` → JSON records |
| 데이터 | `.json` | JSON 파싱 후 pretty-print |
| 이미지 | `.png`, `.jpg`, `.jpeg`, `.webp` | Vision LLM 직접 분석 (텍스트 추출 없음) |

지원하지 않는 확장자는 서버에서 400 오류를 반환한다.

---

## 처리 파이프라인

이미지 파일과 텍스트 파일은 파이프라인이 분기된다.

```
[업로드된 파일]
    ├─ 이미지 (.png/.jpg/.jpeg/.webp)
    │       → call_llm_vision() 로 base64 이미지 직접 전달
    │       → 인텐트별 이미지 프롬프트로 요약
    │       → session_files 저장
    │
    └─ 텍스트/데이터 문서
            → _extract_text() 로 원문 추출
            → 인텐트 기반 LLM 요약 (call_llm)
            → session_files 저장
```

### Step 1a: 텍스트/테이블 추출 (문서/데이터)

포맷 파서가 파일에서 원문 텍스트와 테이블을 추출한다.
- PDF/DOCX: 섹션 헤딩 구조 보존
- CSV: `pandas` DataFrame → JSON 직렬화
- XLSX/XLS: `pandas` + `openpyxl` → JSON records
- JSON: 파싱 후 indent=2 pretty-print
- TXT/MD: UTF-8 디코딩

### Step 1b: Vision 분석 (이미지)

이미지는 텍스트 추출 없이 base64 원본을 Vision LLM에 직접 전달한다.
- 사용 함수: `call_llm_vision(client, model, system, user, image_b64, media_type)`
- Anthropic: `messages[].content[]` 에 `type: "image"` 블록 사용
- OpenAI: `image_url` 블록 (`data:{media_type};base64,...`) 사용
- 별도 API 키 불필요 — 기존 `MODEL_FILE_SUMMARIZATION` 모델 그대로 사용

### Step 2: 인텐트 기반 LLM 요약

추출된 원문을 인텐트에 맞는 프롬프트로 LLM에 전달해 요약한다.
모델: `MODEL_FILE_SUMMARIZATION` env var (default: `DEFAULT_MODEL`).

#### 문서/데이터 프롬프트 지침

| Intent | 추출 대상 | 출력 키 |
|--------|---------|--------|
| `FORMAT_REFERENCE` | 섹션 구조, 헤딩 계층, 문체 특성, 시각화 패턴 (내용 제외) | `format_guidelines` |
| `CONTENT_INCLUDE` | 핵심 주장, 지지 데이터, 결론, 수치 | `key_points` (array) |
| `DATA_SOURCE` | 수치 데이터, 테이블, 통계, 날짜-값 시계열 | `structured_data` |
| `BACKGROUND_CONTEXT` | 주요 개념, 핵심 사실, 관련 엔티티 (원문 20% 이하) | `context_summary` |

#### 이미지 프롬프트 지침 (`_IMAGE_INTENT_PROMPTS`)

이미지 파일에는 별도 프롬프트 셋을 사용한다. 출력 키는 문서와 동일.

| Intent | 추출 대상 |
|--------|---------|
| `FORMAT_REFERENCE` | 레이아웃 패턴, 시각적 계층, 차트/다이어그램 유형 |
| `CONTENT_INCLUDE` | 이미지 내 가시적 텍스트, 수치, 레이블 |
| `DATA_SOURCE` | 축 값, 데이터 포인트, 테이블 셀 |
| `BACKGROUND_CONTEXT` | 이미지가 묘사하는 내용, 가시적 텍스트, 핵심 개념 |

---

## 요약 출력 스키마 (`session_files.summary`)

```json
{
  "file_id": "string",
  "intent": "FORMAT_REFERENCE | CONTENT_INCLUDE | DATA_SOURCE | BACKGROUND_CONTEXT",
  "user_comment": "string",
  "summary": {
    "format_guidelines": {},   // FORMAT_REFERENCE일 때만
    "key_points": [],          // CONTENT_INCLUDE일 때만
    "structured_data": {},     // DATA_SOURCE일 때만
    "context_summary": ""      // BACKGROUND_CONTEXT일 때만
  },
  "original_length_chars": 0,
  "summary_length_chars": 0,
  "compression_ratio": 0.0
}
```

---

## DAG 노드별 파일 요약 사용 방식

| 노드 | 사용하는 인텐트 |
|------|--------------|
| INPUT_ANALYSIS | 전체 (인텐트별 요약 목록을 컨텍스트에 포함) |
| DATA_PROCESSING | `DATA_SOURCE` |
| ANALYSIS | `CONTENT_INCLUDE`, `DATA_SOURCE`, `BACKGROUND_CONTEXT` |
| REPORT_WRITING | `CONTENT_INCLUDE`, `FORMAT_REFERENCE` |

각 노드는 `session_files`에서 자신에게 필요한 인텐트만 필터링해 읽는다:

```sql
SELECT summary FROM session_files
WHERE session_id = ? AND intent IN (?, ?)
```

---

## Rules

- 원문(`raw_content`)은 SQLite에 저장하되 컨텍스트에 직접 투입하지 않는다
- 컨텍스트에 투입되는 것은 항상 `summary`다
- 요약 실패 시 해당 파일의 `summary = null`로 표시하고 DAG는 계속 진행한다
- `user_comment`는 요약 프롬프트에 반드시 포함해 LLM의 추출 방향을 안내한다
