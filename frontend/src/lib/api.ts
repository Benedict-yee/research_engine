const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw Object.assign(new Error(err.detail ?? res.statusText), { status: res.status });
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

// ── Sessions ──────────────────────────────────────────────────────────────────

export interface FileUpload {
  filename: string;
  content_base64: string;
  intent: string;
  comment?: string;
}

export interface Session {
  id: string;
  status: 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED';
  query: string;
  name: string | null;
  failure_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface SessionFile {
  id: string;
  filename: string;
  format: string;
  intent: string;
  user_comment: string | null;
  original_length: number;
  summary_length: number;
  created_at: string;
}

export interface DagNode {
  id: string;
  node_type: string;
  status: 'PENDING' | 'RUNNING' | 'AWAITING_APPROVAL' | 'COMPLETED' | 'FAILED';
  depends_on: string;
  version: number;
  retry_count: number;
}

export interface SessionStatus {
  session: Session;
  nodes: DagNode[];
}

export interface TokenUsage {
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_usd: number;
}

export const api = {
  // Sessions
  listSessions: (q?: string) =>
    req<Session[]>(`/sessions${q ? `?q=${encodeURIComponent(q)}` : ''}`),

  createSession: (body: { query: string; files?: FileUpload[] }) =>
    req<{ session_id: string; files_processed: number }>('/sessions', {
      method: 'POST',
      body: JSON.stringify({ ...body, files: body.files ?? [] }),
    }),

  patchSession: (id: string, name: string) =>
    req<{ ok: boolean }>(`/sessions/${id}`, {
      method: 'PATCH',
      body: JSON.stringify({ name }),
    }),

  deleteSession: (id: string) =>
    req<void>(`/sessions/${id}`, { method: 'DELETE' }),

  runSession: (id: string) =>
    req<{ session_id: string; status: string }>(`/sessions/${id}/run`, { method: 'POST' }),

  getSessionStatus: (id: string) =>
    req<SessionStatus>(`/sessions/${id}/status`),

  getNodeOutput: (sessionId: string, nodeId: string) =>
    req<Record<string, unknown>>(`/sessions/${sessionId}/nodes/${nodeId}`),

  getTokenUsage: (id: string) =>
    req<TokenUsage>(`/sessions/${id}/token_usage`),

  getSessionFiles: (id: string) =>
    req<SessionFile[]>(`/sessions/${id}/files`),

  approveNode: (sessionId: string, nodeId: string, params?: Record<string, unknown>) =>
    req<{ approved: boolean }>(`/sessions/${sessionId}/nodes/${nodeId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ params: params ?? {} }),
    }),

  rerunNode: (sessionId: string, nodeId: string, params?: Record<string, unknown>) =>
    req<{ new_node_id: string }>(`/sessions/${sessionId}/nodes/${nodeId}/rerun`, {
      method: 'POST',
      body: JSON.stringify({ params: params ?? {} }),
    }),

  exportReport: (sessionId: string, format: 'pdf' | 'docx' | 'markdown') =>
    `${BASE}/sessions/${sessionId}/export?format=${format}`,

  // Templates
  listTemplates: () =>
    req<{ id: string; name: string; description: string; created_at: string }[]>('/templates'),

  getTemplate: (id: string) =>
    req<{ id: string; name: string; description: string; dag_definition: unknown[]; created_at: string }>(`/templates/${id}`),

  createTemplate: (body: { name: string; description?: string; session_id: string }) =>
    req<{ template_id: string }>('/templates', { method: 'POST', body: JSON.stringify(body) }),

  deleteTemplate: (id: string) =>
    req<void>(`/templates/${id}`, { method: 'DELETE' }),
};

// ── WebSocket URL ─────────────────────────────────────────────────────────────

export function wsUrl(sessionId: string): string {
  const url = new URL(BASE);
  const protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  return `${protocol}//${url.host}/sessions/${sessionId}/stream`;
}
