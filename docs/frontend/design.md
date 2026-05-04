# Frontend Design

## Tech Stack

- **Framework**: Next.js (Pages Router)
- **UI**: CopilotKit + Tailwind CSS
- **Server state**: React Query (`@tanstack/react-query`) — REST 폴링 및 캐싱
- **WebSocket**: 네이티브 `WebSocket` + 커스텀 훅
- **파일 업로드**: `react-dropzone`
- **API 호출**: FastAPI 백엔드 직접 호출 — Next.js API route 레이어 없음

---

## 페이지 구조

```
/                       → 세션 목록 + 새 세션 생성 폼
/sessions/[id]          → DAG 실행 뷰 (메인 화면)
/sessions/[id]/report   → 최종 보고서 뷰 + 내보내기
/templates              → 템플릿 목록/관리
```

---

## 레이아웃

```
┌──────────────┬───────────────────────────────────┬─────────────────────┐
│  Left        │  Header                            │                     │
│  Sidebar     │  [≡] [Logo]        [◀ Outputs] [▶]│                     │
│  (토글 가능) ├───────────────────────────────────┤  Right Sidebar      │
│              │  Page Content                      │  (토글 가능)        │
│  [+ New]     │                                    │                     │
│  [🔍 Search] │  [현재 페이지 컨텐츠]              │  ▼ Roadmap          │
│              │                                    │  INPUT → KEYWORD    │
│  ▶ Sessions  │                                    │  → SEARCH → ...     │
│              │                                    │                     │
│  ▶ Files     │                                    │  ▼ INPUT_ANALYSIS   │
│              │                                    │    ...              │
│  Token/Cost  │                                    │  ▶ KEYWORD_EXTRACT  │
└──────────────┴───────────────────────────────────┴─────────────────────┘
                              CopilotKit Chat (오른쪽 슬라이드 패널, 토글)
```

### Header

- Main Area 상단에 위치 (Left Sidebar와 같은 높이에서 시작하지 않음)
- 좌측: Left Sidebar 토글 버튼(`≡`) + 로고/브랜드 영역 (기본 플레이스홀더로 채움)
- 우측: Right Sidebar(산출물) 토글 버튼 + CopilotKit 채팅 패널 토글 버튼

### 우측 산출물 사이드바 (Right Sidebar, 토글 가능)

세션 진행 중/완료 후 중간 산출물을 모두 표시. 기본 접힌 상태로 시작.

```
┌──────────────────────────────────────┐
│  ▼ Roadmap                           │  ← 펼침/접기 가능
│                                      │
│  INPUT → KEYWORD → SEARCH×N          │
│  → AGGREGATE → PROCESS               │
│  → ANALYSIS → VIZ → WRITING          │
│  → REVIEW                            │
│                                      │
│  각 노드: 상태 아이콘 (○ ⟳ ✓ ✕ ⏸)  │
├──────────────────────────────────────┤
│  ▼ INPUT_ANALYSIS        ✓           │  ← 완료 노드, 기본 펼침
│    요약된 쿼리 의도, 범위 등         │
├──────────────────────────────────────┤
│  ▼ KEYWORD_EXTRACTION    ✓           │
│    • "전기차 시장 점유율 2024"        │
│    • "BYD Tesla 경쟁 분석"           │
├──────────────────────────────────────┤
│  ▶ WEB_SEARCH (3/5)      ⟳           │  ← 실행 중, 기본 접힘
├──────────────────────────────────────┤
│  ○ DATA_AGGREGATION                  │  ← 대기 중, 접힘
│  ○ DATA_PROCESSING                   │
│  ○ ANALYSIS                          │
│  ○ VISUALIZATION                     │
│  ○ REPORT_WRITING                    │
│  ○ REVIEW                            │
└──────────────────────────────────────┘
```

**동작 규칙:**
- Roadmap 섹션: 항상 최상단 고정. 클릭으로 펼침/접음.
- 각 노드 산출물 섹션: 노드 완료 시 자동으로 펼쳐짐. 이후 수동으로 접기 가능.
- `PENDING` 노드는 이름만 표시 (산출물 없음).
- `RUNNING` 노드는 스피너와 함께 접힌 상태 유지.
- `AWAITING_APPROVAL` 노드는 강조 표시 + 펼쳐짐.
- `FAILED` 노드는 에러 메시지만 표시.
- 각 섹션 헤더 우측에 노드 상태 아이콘 표시.
- 산출물 렌더링은 `NODE_RENDERERS` 매핑 그대로 재사용 (`SessionView`의 카드와 동일 컴포넌트).

### 사이드바 (왼쪽, 토글 가능)

접힌 상태에서는 아이콘만 표시. 펼친 상태 구조 (위→아래):

```
┌─────────────────────────┐
│  [+ New Session    ]    │  ← 새 세션 시작
│  [🔍 Search Session]    │  ← 세션명 검색 (인라인 인풋 토글)
├─────────────────────────┤
│  ▶ Sessions             │  ← 접을 수 있는 탭
│    • 글로벌 전기차 분석  ⋯ │  ← ⋯ 클릭 시 드롭다운 (이름 변경 / 삭제)
│    • AI 반도체 시장      ⋯ │
│    • ...                 │
├─────────────────────────┤
│  ▶ Files                │  ← 접을 수 있는 탭
│    📄 report_2023.pdf   │
│       "섹션 구조 참고"  │
│    📊 market_data.csv   │
│       "Q1-Q3 수치"      │
├─────────────────────────┤
│  Token / Cost  (고정)   │  ← 최하단 고정
└─────────────────────────┘
```

**세션 목록 탭:**
- 기본 접힌 상태. 클릭으로 펼침/접음.
- 각 세션명은 사용자 질문을 자동 요약해 저장 (`POST /sessions` 응답에 `name` 포함).
- 각 항목 우측 `⋯` 버튼 → 드롭다운: **이름 변경** / **삭제**
  - 이름 변경: 인라인 편집 → `PATCH /sessions/{id}`
  - 삭제: 확인 다이얼로그 → `DELETE /sessions/{id}`

**Files 탭:**
- 현재 세션에 첨부된 파일 목록과 각 파일에 입력한 코멘트를 표시.
- 파일명 클릭 시 업로드 시 지정한 Intent와 코멘트 툴팁 표시.

**Search Session:**
- 버튼 클릭 시 사이드바 상단에 인라인 검색 인풋 표시.
- 세션명 기준 클라이언트 사이드 필터링 (목록 로컬 보유 시) 또는 `GET /sessions?q={keyword}`.

---

## 컴포넌트 계층

```
<RootLayout>
  <CopilotKitProvider>          ← copilotkit.md 참고 (FastAPI 직접 연결)
    <Sidebar isOpen={sidebarOpen}>
      <NewSessionButton />
      <SearchSessionButton />       ← 클릭 시 <SearchInput /> 인라인 표시
      <CollapsibleTab label="Sessions">
        <SessionList>
          <SessionItem>            ← 각 항목에 <SessionMenu /> (이름변경/삭제)
        </SessionList>
      </CollapsibleTab>
      <CollapsibleTab label="Files">
        <AttachmentList />         ← 파일명 + 코멘트
      </CollapsibleTab>
      <TokenUsagePanel />          ← 최하단 고정
    </Sidebar>

    <MainArea>
      <Header>
        <SidebarToggleButton />    ← Left Sidebar 토글
        <Logo />
        <OutputsSidebarToggleButton />  ← Right Sidebar 토글
        <CopilotToggleButton />
      </Header>
      <PageContent>
        / → <NewSessionForm />
        /sessions/[id] → <SessionView />
        /sessions/[id]/report → <ReportView />
      </PageContent>
      <OutputsSidebar isOpen={outputsSidebarOpen}>   ← Right Sidebar
        <CollapsibleSection label="Roadmap">
          <DagRoadmap />           ← 노드 순서 + 상태 아이콘
        </CollapsibleSection>
        {nodes.map(node =>
          <CollapsibleSection label={node.type} status={node.status}>
            <NodeOutputCard node={node} />   ← SessionView와 동일 컴포넌트 재사용
          </CollapsibleSection>
        )}
      </OutputsSidebar>
    </MainArea>

    <CopilotSidebar />             ← 오른쪽 슬라이드 패널
  </CopilotKitProvider>
</RootLayout>
```

---

## 메인 페이지 / 세션 생성 폼 (`NewSessionForm`)

### 전체 레이아웃

```
┌──────────────────────────────────────────────────────────────┐
│                                                              │
│                   Research Engine                            │
│                                                              │
│   무엇이든 물어보세요. 보고서 주제, 시장 분석, 기술 조사 등  │
│   어떤 질문이든 체계적으로 분석해 드립니다.                  │
│                                                              │
│   참고 자료가 있다면 아래 버튼으로 파일을 추가하세요.        │
│   파일 종류에 맞는 버튼을 클릭하면 해당 형식만 선택 가능한  │
│   파일 탐색기가 열립니다. 파일 추가 후 오른쪽 입력란에       │
│   AI에게 전달할 코멘트를 작성해 주세요.                      │
│   (예: "이 보고서의 섹션 구조를 참고해 주세요")              │
│                                                              │
│   파일 없이 텍스트만으로도 분석을 시작할 수 있습니다.        │
│                                                              │
├──────────────────────────────────────────────────────────────┤
│  파일 추가                                                    │
│                                                              │
│  [📄 문서]  [📊 데이터]  [🖼 이미지]  [📋 기타]              │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ 📄 2023_annual_report.pdf  [형식 참고 ▼]  [✕]        │   │
│  │ 코멘트: [작년 보고서 - 섹션 구조를 참고해주세요    ] │   │
│  └──────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────┐   │
│  │ 📊 market_data.csv         [데이터 분석 ▼]  [✕]      │   │
│  │ 코멘트: [Q1~Q3 시장 점유율 수치입니다               ] │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
├──────────────────────────────────────────────────────────────┤
│  [텍스트 입력창 — 분석 주제나 질문을 입력하세요   ] [전송 ▶] │
└──────────────────────────────────────────────────────────────┘
```

### 웰컴 메시지

- 세션이 없는 초기 진입 시에만 표시.
- 기존 세션으로 복귀할 때는 표시하지 않음.

### 파일 추가 버튼

Intent 분류에 따라 버튼을 나누고, 버튼별로 허용 확장자를 지정해 파일 탐색기를 열어준다.

| 버튼 | Intent | 허용 확장자 |
|------|--------|------------|
| 📄 문서 | `FORMAT_REFERENCE` / `CONTENT_INCLUDE` / `BACKGROUND_CONTEXT` | `.pdf`, `.docx`, `.doc`, `.txt`, `.md` |
| 📊 데이터 | `DATA_SOURCE` | `.csv`, `.xlsx`, `.xls`, `.json` |
| 🖼 이미지 | `BACKGROUND_CONTEXT` | `.png`, `.jpg`, `.jpeg`, `.webp` |
| 📋 기타 | `BACKGROUND_CONTEXT` | 제한 없음 |

버튼 클릭 → `<input type="file" accept="...">` 트리거 (드래그앤드롭 없음, 명시적 선택만).

**클라이언트 확장자 검증**: 파일 선택 후 `handleFileSelected`에서 `pendingAccept` 목록과 확장자를 대조한다. 불일치 파일이 있으면 업로드를 전량 거부하고 `"지원하지 않는 형식: {파일명}"` 에러 메시지를 파일 섹션 하단에 표시한다. `기타` 버튼(`accept="*"`)은 검증을 건너뛴다.

**서버사이드 검증**: `POST /sessions` 요청 시 백엔드에서도 `ALL_ALLOWED_EXTENSIONS`와 대조해 미허용 확장자를 400으로 거부한다.

### 파일 행 구성

파일 선택 직후 목록에 행이 추가된다.

```
┌──────────────────────────────────────────────────────────┐
│ {파일 아이콘} {파일명}     [Intent 드롭다운 ▼]   [✕ 삭제] │
│ 코멘트: [                                              ]  │
└──────────────────────────────────────────────────────────┘
```

- **Intent 드롭다운**: 버튼 종류에 따라 기본값이 자동 선택되나 변경 가능.
- **코멘트 입력란**: 한 줄 텍스트 인풋. 비워도 전송 가능.

**Intent 선택지:**

| 값 | UI 라벨 | 설명 툴팁 |
|----|---------|----------|
| `FORMAT_REFERENCE` | 형식 참고 | 이 파일의 구성/문체를 참고합니다. 내용은 보고서에 포함되지 않습니다. |
| `CONTENT_INCLUDE` | 내용 포함 | 이 파일의 핵심 내용을 보고서에 직접 포함합니다. |
| `DATA_SOURCE` | 데이터 분석 | 수치/테이블 데이터를 분석에 활용합니다. |
| `BACKGROUND_CONTEXT` | 배경 참고 | 배경 지식으로 활용하되 직접 인용하지 않습니다. |

### 파일 없이 전송 시 확인 다이얼로그

첨부 파일 없이 전송 버튼을 누르면 다음 확인 모달을 표시한다.

```
┌──────────────────────────────────────────┐
│  파일 없이 진행하시겠습니까?              │
│                                          │
│  첨부된 파일이 없습니다.                 │
│  입력하신 텍스트만으로 분석을 진행합니다. │
│  참고 자료가 있으면 결과의 정확도가      │
│  높아질 수 있습니다.                     │
│                                          │
│  [취소]              [파일 없이 진행]    │
└──────────────────────────────────────────┘
```

- **취소**: 모달 닫고 폼으로 복귀.
- **파일 없이 진행**: `POST /sessions` 호출, 세션 시작.

### 전송 흐름

1. 파일이 있는 경우: 각 파일 `POST /sessions/{id}/files` 업로드 → `POST /sessions` 세션 시작 → `/sessions/[id]`로 이동.
2. 파일이 없는 경우: 확인 다이얼로그 → 확인 시 `POST /sessions` → `/sessions/[id]`로 이동.

---

## DAG 실행 뷰 (`SessionView`)

### 전체 레이아웃

```
┌──────────────────────────────────────────────────┐
│  Session: "글로벌 전기차 시장 분석"    ● RUNNING  │
├──────────────────────────────────────────────────┤
│  [DAG Progress]  (상단 — 수평 스텝 형태)          │
│                                                  │
│  INPUT → KEYWORD → SEARCH×3 → PROCESS →         │
│  ANALYSIS → VIZ → WRITING → REVIEW              │
│                                                  │
├──────────────────────────────────────────────────┤
│  [Node Output Feed]  (스크롤 가능한 카드 목록)    │
│                                                  │
│  ┌─ INPUT_ANALYSIS ✓ ──────────────────────┐    │
│  │  ...                                    │    │
│  └─────────────────────────────────────────┘    │
│  ┌─ KEYWORD_EXTRACTION ⏸ AWAITING APPROVAL ─┐   │
│  │  ...                                    │    │
│  └─────────────────────────────────────────┘    │
└──────────────────────────────────────────────────┘
```

### DAG 노드 상태별 UI

| Status | 색상 | 아이콘 | 동작 |
|--------|------|--------|------|
| `PENDING` | 회색 | ○ | 비활성 |
| `RUNNING` | 파란색 | ⟳ 스피너 | 펄스 애니메이션 |
| `AWAITING_APPROVAL` | 주황색 | ⏸ | 카드 강조 + 승인 버튼 표시 |
| `COMPLETED` | 초록색 | ✓ | 클릭하면 출력 카드 확장 |
| `FAILED` | 빨간색 | ✕ | 에러 메시지 + 재시도 버튼 |

### 노드 출력 카드 (NodeOutputCard)

노드 타입별로 렌더링 방식이 다르다:

```typescript
// 노드 타입 → 렌더러 매핑
const NODE_RENDERERS = {
  INPUT_ANALYSIS:      InputAnalysisCard,
  KEYWORD_EXTRACTION:  KeywordCard,
  WEB_SEARCH:          SearchResultCard,
  DATA_AGGREGATION:    AggregationCard,
  DATA_PROCESSING:     ProcessingCard,    // before/after diff 표시
  ANALYSIS:            AnalysisCard,      // insight 목록
  VISUALIZATION:       VisualizationCard, // 이미지 + 생성 코드 토글
  REPORT_WRITING:      ReportDraftCard,
  REVIEW:              ReviewCard,        // APPROVED/REVISE 배지
}
```

**ProcessingCard**: transformation의 `before` / `after`를 diff 형태로 시각화

**VisualizationCard**:
```
┌─────────────────────────────────────┐
│  [차트 이미지]                       │
│  matplotlib · bar chart             │
│  [코드 보기 ▾]                      │
└─────────────────────────────────────┘
```
이미지 src: `GET /static/viz/{session_id}_{chart_id}.png`

**ReviewCard**: `REVISE`일 때 이슈 목록을 severity별 색상으로 표시

---

## Human-in-the-Loop 승인 UI

`AWAITING_APPROVAL` 상태 노드는 카드 하단에 액션 영역이 표시된다.

```
┌─────────────────────────────────────────────────────┐
│  KEYWORD_EXTRACTION  ⏸ 승인 대기                    │
│                                                     │
│  추출된 키워드:                                      │
│  • "전기차 시장 점유율 2024" (high)                  │
│  • "BYD Tesla 경쟁 분석" (high)                     │
│  • "배터리 기술 트렌드" (medium)                     │
│                                                     │
│  [키워드 추가/수정]  ← 선택적 오버라이드 입력        │
│                                                     │
│  [이대로 진행]          [수정 후 진행]               │
└─────────────────────────────────────────────────────┘
```

"이대로 진행" → `POST /sessions/{id}/nodes/{node_id}/approve` (body 없음)
"수정 후 진행" → `POST /sessions/{id}/nodes/{node_id}/approve` (body: `{ params: { overrides } }`)

---

## WebSocket 이벤트 핸들링

### 커스텀 훅: `useSessionStream`

```typescript
function useSessionStream(sessionId: string) {
  // 연결
  // 자동 재연결: 최대 5회, 1s → 2s → 4s → 8s → 16s backoff
  // 이벤트 → React Query 캐시 업데이트
}
```

### 이벤트별 UI 반응

| 이벤트 | UI 반응 |
|--------|---------|
| `node_started` | 해당 노드 상태 → RUNNING, 스피너 표시 |
| `node_completed` | 상태 → COMPLETED, 출력 카드 자동 추가 |
| `node_awaiting_approval` | 상태 → AWAITING_APPROVAL, 카드 강조, 스크롤 이동 |
| `node_failed` | 상태 → FAILED, 에러 토스트 + 재시도 버튼 |
| `session_completed` | 전체 완료 배너 + "보고서 보기" 버튼 |
| `session_failed` | 실패 배너 (reason: BUDGET_EXCEEDED / TIMEOUT / NODE_FAILED) |

WebSocket 연결 불가 시 폴링으로 자동 폴백: `GET /sessions/{id}/status` 3초 간격.

---

## 최종 보고서 뷰 (`ReportView`)

```
┌────────────────────────────────────────────────────┐
│  보고서 제목                                        │
│  내보내기: [PDF] [DOCX] [Markdown]                 │
├────────────────────────────────────────────────────┤
│  1. 서론                                            │
│  2. 분석                                            │
│     [차트 이미지 인라인 표시]                       │
│  3. 논의                                            │
│  4. 결론                                            │
│  참고문헌                                           │
└────────────────────────────────────────────────────┘
```

내보내기 버튼 → `GET /sessions/{id}/export?format=pdf|docx|markdown`
응답을 `blob`으로 받아 브라우저 다운로드 트리거.

---

## 에러 상태 처리

| 상황 | 처리 |
|------|------|
| 노드 FAILED | 카드에 에러 메시지 + `POST .../rerun` 재시도 버튼 |
| BUDGET_EXCEEDED | 세션 상단 배너: "예산 초과 — MAX_COST_USD 설정 확인" |
| TIMEOUT | 세션 상단 배너: "세션 시간 초과" |
| WebSocket 단절 | 상단 연결 상태 표시 + 폴링 폴백 자동 전환 |
| 미허용 확장자 선택 | 파일 섹션에 인라인 에러: "지원하지 않는 형식: {파일명}" — 파일 목록에 추가하지 않음 |
| 파일 요약 실패 | 업로드 파일 카드에 경고: "요약 실패 — 이 파일은 제외됩니다" |
| export 중 세션 미완료 | 409 응답 → "보고서 생성 완료 후 내보내기 가능합니다" 토스트 |

---

## 토큰/비용 패널 (`TokenUsagePanel`)

사이드바 최하단 고정. `GET /sessions/{id}/token_usage` 폴링 (5초 간격).

표시 비용 = **백엔드 에이전트 전체 + CopilotKit(frontend) LLM 호출 비용의 합산**.

```
┌─────────────────────────┐
│  토큰 사용량             │
│  입력:  12,450           │
│  출력:   3,210           │
│                         │
│  비용:  $0.043 / $1.00  │
│  ████░░░░░░░░  4.3%     │
└─────────────────────────┘
```

- 비용 분자: 백엔드 `token_usage` 합산 + CopilotKit 사용 토큰 추정치 (프론트에서 별도 누적)
- 분모: `MAX_COST_USD` 환경변수 값
- `MAX_COST_USD` 80% 초과 시 진행 바 색상 주황색으로 전환
- 100% 초과(세션 강제 중단) 시 빨간색
