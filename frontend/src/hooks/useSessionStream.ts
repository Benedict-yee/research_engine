import { useEffect, useRef, useCallback } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { wsUrl } from '@/lib/api';

export type StreamEvent =
  | { event: 'node_started'; node_id: string; node_type: string }
  | { event: 'node_completed'; node_id: string; node_type: string }
  | { event: 'node_awaiting_approval'; node_id: string }
  | { event: 'node_failed'; node_id: string; error: string }
  | { event: 'session_completed'; session_id: string }
  | { event: 'session_failed'; session_id: string; reason: string };

interface Options {
  onEvent?: (e: StreamEvent) => void;
}

export function useSessionStream(sessionId: string | null, { onEvent }: Options = {}) {
  const qc = useQueryClient();
  const wsRef = useRef<WebSocket | null>(null);
  const attemptsRef = useRef(0);
  const mountedRef = useRef(true);
  const timeoutRef = useRef<NodeJS.Timeout | null>(null);

  const invalidate = useCallback(() => {
    if (!sessionId) return;
    qc.invalidateQueries({ queryKey: ['session-status', sessionId] });
    qc.invalidateQueries({ queryKey: ['token-usage', sessionId] });
  }, [qc, sessionId]);

  const connect = useCallback(() => {
    if (!sessionId || !mountedRef.current) return;

    const ws = new WebSocket(wsUrl(sessionId));
    wsRef.current = ws;

    ws.onopen = () => {
      attemptsRef.current = 0;
    };

    ws.onmessage = (e) => {
      try {
        const payload = JSON.parse(e.data) as StreamEvent;
        onEvent?.(payload);
        invalidate();

        // Invalidate specific node output when completed
        if (payload.event === 'node_completed') {
          qc.invalidateQueries({ queryKey: ['node-output', sessionId, payload.node_id] });
        }
      } catch {
        // ignore parse errors
      }
    };

    ws.onclose = () => {
      if (!mountedRef.current) return;
      const delay = Math.min(1000 * Math.pow(2, attemptsRef.current), 16000);
      attemptsRef.current++;
      if (attemptsRef.current <= 5) {
        timeoutRef.current = setTimeout(connect, delay);
      }
    };

    ws.onerror = () => ws.close();
  }, [sessionId, invalidate, onEvent, qc]);

  useEffect(() => {
    mountedRef.current = true;
    connect();
    return () => {
      mountedRef.current = false;
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
      wsRef.current?.close();
    };
  }, [connect]);
}
