# Web Search Tool

## Integration

Called by the FastAPI DAG engine during WEB_SEARCH node execution.
Each WEB_SEARCH node is an independent async task; results are stored
separately in SQLite under distinct `node_id`s.

---

## Input

```json
{ "query": "string" }
```

## Output

```json
{
  "keyword": "string",
  "trusted_count": 2,
  "results": [
    {
      "title": "string",
      "summary": "string",
      "url": "string",
      "source_type": "academic | government | news | institutional | web",
      "trust_level": "high | medium | low",
      "confidence": 0.9
    }
  ]
}
```

결과는 `confidence` 내림차순으로 정렬되어 반환된다.
`trusted_count`는 `trust_level == "high"`인 결과 수.

---

## 소스 신뢰도 분류

### 신뢰 등급 (trust_level)

| 등급 | confidence | 해당 소스 |
|------|-----------|---------|
| `high` | 0.85 – 0.95 | 학술 저널, .gov/.edu 도메인, 국제기구 |
| `medium` | 0.60 | 주요 언론사, 공신력 있는 연구/컨설팅 기관 |
| `low` | 0.30 | 그 외 일반 웹사이트 |
| `excluded` | — | 포럼/SNS (항상 차단) |

### 항상 차단되는 소스 (excluded)

Reddit, Twitter/X, Instagram, Facebook, TikTok, Pinterest, YouTube, LinkedIn,
Medium, Substack, Tumblr, Discord, Quora, Telegram, Snapchat, Threads, Weibo, 4chan 등
익명 커뮤니티 및 SNS 플랫폼은 `WEB_SEARCH_MIN_TRUST` 설정과 무관하게 항상 제외된다.

### 고신뢰(high) 소스 예시

**학술 데이터베이스 / 프리프린트**
- PubMed / NCBI (`pubmed.ncbi.nlm.nih.gov`, `ncbi.nlm.nih.gov`)
- arXiv (`arxiv.org`)
- Cochrane Library (`cochranelibrary.com`)
- JSTOR (`jstor.org`)

**학술 출판사**
- Nature, Science, Cell, The Lancet, NEJM, BMJ, JAMA
- Springer, Wiley, Elsevier/ScienceDirect, Oxford UP, Cambridge UP
- IEEE, ACM, PLOS, MDPI, Frontiers, SAGE, Karger

**국제기구 / 정부**
- WHO, UN, World Bank, IMF, OECD, EU/Eurostat, UNICEF, FAO, IAEA
- 모든 `.gov` 도메인 (NIH, CDC, FDA 등)
- 모든 `.edu` / `.ac` 도메인 (대학교)

### 중신뢰(medium) 소스 예시

Reuters, AP, BBC, NYT, Washington Post, The Economist, FT, WSJ, Bloomberg, The Guardian,
Scientific American, Science News, STAT News,
Mayo Clinic, Cleveland Clinic, Statista,
McKinsey, Deloitte, PwC, KPMG, Gartner, IDC,
RAND, Pew Research, Brookings, CFR

---

## 필터링 동작

```
[원시 검색 결과 10개]  ← 필터링 여유분 확보를 위해 5→10으로 요청 수 증가
        ↓
[excluded 소스 제거]
        ↓
[WEB_SEARCH_MIN_TRUST 미만 소스 제거]  ← 기본값: "low" (excluded만 제거)
        ↓
[confidence 내림차순 정렬]
        ↓
[WEB_SEARCH node 출력으로 저장]
```

### WEB_SEARCH_MIN_TRUST 설정값

| 값 | 동작 |
|----|------|
| `low` (기본) | excluded 소스만 차단, 나머지는 신뢰도 순으로 정렬 |
| `medium` | excluded + low 차단 — 주요 언론/기관 이상만 포함 |
| `high` | excluded + low + medium 차단 — 학술/정부 출처만 포함 |

---

## Rules

- `excluded` 소스는 `WEB_SEARCH_MIN_TRUST` 값과 무관하게 항상 제외된다
- 검색 API에 요청하는 결과 수는 10개 (`_FETCH_COUNT`)로 고정 — 필터링 후 여유분 확보용
- Provider 우선순위: `SERPER_API_KEY` → `BRAVE_API_KEY` → mock
- WEB_SEARCH 노드 캐시는 `WEB_SEARCH_CACHE_TTL_HOURS` 시간 동안 재사용 (신뢰도 필터도 캐시에 적용된 채 저장됨)
