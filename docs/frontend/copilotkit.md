# CopilotKit Integration

## 역할

CopilotKit은 UI 레이어의 AI 어시스턴트 인터페이스를 담당한다.
DAG 실행은 FastAPI가 처리하며, CopilotKit은:
- 현재 세션 상태를 컨텍스트로 읽어 사용자 질문에 답변
- 사용자가 채팅으로 특정 액션(승인, 재실행, 키워드 수정 등)을 요청할 수 있게 함
- Human-in-the-loop 승인을 채팅 인터페이스에서도 처리 가능하게 함

---

## 설치

```bash
npm install @copilotkit/react-core @copilotkit/react-ui @copilotkit/runtime
```

---

## Provider 설정

App Router API route를 사용하지 않는다. `runtimeUrl`에 FastAPI 백엔드 엔드포인트를 직접 지정한다.

```tsx
import { CopilotKit } from "@copilotkit/react-core";

export default function RootLayout({ children }) {
  return (
    <html>
      <body>
        <CopilotKit runtimeUrl={process.env.NEXT_PUBLIC_API_URL + "/copilotkit"}>
          {children}
        </CopilotKit>
      </body>
    </html>
  );
}
```

`NEXT_PUBLIC_API_URL` 환경변수를 `.env.local`에 설정한다 (예: `http://localhost:8000`).
`COPILOTKIT_API_KEY`는 FastAPI 백엔드에서 관리한다.

---

## useCopilotReadable — 컨텍스트 공유

CopilotKit이 현재 세션 상태를 인지할 수 있도록 핵심 상태를 공유한다.
**모든 데이터를 공유하지 않는다** — 토큰 낭비를 막기 위해 필요한 것만.

### 공유할 것

```typescript
// 현재 세션 개요
useCopilotReadable({
  description: "현재 세션 상태",
  value: {
    sessionId,
    query,
    status,           // PENDING | RUNNING | COMPLETED | FAILED
    currentNode,      // 현재 실행 중인 노드 타입
    completedNodes,   // 완료된 노드 ID 목록
    awaitingApproval, // 승인 대기 중인 노드 ID (있으면)
    costSoFar,        // 현재까지 누적 비용
  }
});

// 승인 대기 중인 노드의 출력 (있을 때만)
useCopilotReadable({
  description: "승인 대기 중인 노드 출력",
  value: awaitingNode?.output ?? null,
  available: awaitingNode != null ? "enabled" : "disabled",
});
```

### 공유하지 않을 것
- 전체 node_outputs 목록 (크기가 큼)
- raw 파일 내용
- 웹 검색 결과 전체

---

## useCopilotAction — 채팅에서 액션 실행

사용자가 채팅 인터페이스에서 자연어로 요청할 수 있는 액션을 정의한다.

### 노드 승인

```typescript
useCopilotAction({
  name: "approveNode",
  description: "승인 대기 중인 노드를 승인하고 DAG를 계속 진행합니다",
  parameters: [
    {
      name: "overrides",
      type: "object",
      description: "노드 파라미터 오버라이드 (선택적). 예: 키워드 수정",
      required: false,
    }
  ],
  handler: async ({ overrides }) => {
    await fetch(`/api/sessions/${sessionId}/nodes/${awaitingNodeId}/approve`, {
      method: "POST",
      body: JSON.stringify({ params: overrides }),
    });
  },
});
```

### 노드 재실행

```typescript
useCopilotAction({
  name: "rerunNode",
  description: "특정 노드를 다른 파라미터로 재실행합니다",
  parameters: [
    { name: "nodeId", type: "string", description: "재실행할 노드 ID" },
    { name: "params", type: "object", description: "오버라이드할 파라미터" },
  ],
  handler: async ({ nodeId, params }) => {
    await fetch(`/api/sessions/${sessionId}/nodes/${nodeId}/rerun`, {
      method: "POST",
      body: JSON.stringify({ params }),
    });
  },
});
```

### 보고서 내보내기

```typescript
useCopilotAction({
  name: "exportReport",
  description: "완료된 보고서를 지정한 형식으로 내보냅니다",
  parameters: [
    {
      name: "format",
      type: "string",
      enum: ["pdf", "docx", "markdown"],
      description: "내보내기 형식",
    }
  ],
  handler: async ({ format }) => {
    window.open(`/api/sessions/${sessionId}/export?format=${format}`);
  },
});
```

---

## CopilotSidebar 설정

```tsx
import { CopilotSidebar } from "@copilotkit/react-ui";
import "@copilotkit/react-ui/styles.css";

export function AppShell({ children }) {
  return (
    <CopilotSidebar
      defaultOpen={false}
      labels={{
        title: "Research Assistant",
        initial: "보고서 생성을 도와드릴게요. 진행 상황을 확인하거나 키워드를 수정할 수 있습니다.",
      }}
    >
      {children}
    </CopilotSidebar>
  );
}
```

---

## Human-in-the-Loop 흐름 (채팅 연동)

`AWAITING_APPROVAL` 이벤트 수신 시 CopilotKit 채팅에 자동 메시지를 푸시할 수 있다:

```typescript
const { append } = useCopilotChat();

useEffect(() => {
  if (awaitingNode) {
    append({
      role: "assistant",
      content: `**${awaitingNode.node_type}** 노드가 완료되어 승인을 기다리고 있습니다.\n\n` +
               `결과를 확인하고 "이대로 진행" 또는 수정 사항을 알려주세요.`,
    });
  }
}, [awaitingNode?.node_id]);
```

사용자가 채팅에서 "진행해", "승인", "키워드 X를 Y로 바꿔서 진행해" 등의 자연어로
응답하면 `approveNode` 액션이 자동 호출된다.

---

## 컨텍스트 공유 전략 요약

| 데이터 | 공유 여부 | 이유 |
|--------|----------|------|
| 세션 status / currentNode | ✅ | 어시스턴트가 진행 상황을 파악하기 위해 필수 |
| 승인 대기 노드 출력 | ✅ (대기 중일 때만) | 사용자 결정을 돕기 위해 필요 |
| 누적 비용 | ✅ | 예산 관련 질문에 답변 가능 |
| 전체 노드 출력 목록 | ❌ | 너무 크고 대부분 불필요 |
| 파일 원문 / raw_content | ❌ | 이미 요약됨; 원문은 불필요 |
| WebSocket 원시 이벤트 | ❌ | React Query 캐시를 통해 간접 접근 |
