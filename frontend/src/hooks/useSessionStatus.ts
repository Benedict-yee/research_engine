import { useQuery } from '@tanstack/react-query';
import { api, DagNode, SessionStatus } from '@/lib/api';

export function useSessionStatus(sessionId: string | null) {
  return useQuery<SessionStatus>({
    queryKey: ['session-status', sessionId],
    queryFn: () => api.getSessionStatus(sessionId!),
    enabled: !!sessionId,
    refetchInterval: (query) => {
      const status = query.state.data?.session?.status;
      // Poll while running; stop when terminal
      if (status === 'RUNNING' || status === 'PENDING') return 3000;
      return false;
    },
    staleTime: 1000,
  });
}

export function useTokenUsage(sessionId: string | null) {
  return useQuery({
    queryKey: ['token-usage', sessionId],
    queryFn: () => api.getTokenUsage(sessionId!),
    enabled: !!sessionId,
    refetchInterval: 5000,
    staleTime: 3000,
  });
}

export function useNodeOutput(sessionId: string | null, nodeId: string | null) {
  return useQuery({
    queryKey: ['node-output', sessionId, nodeId],
    queryFn: () => api.getNodeOutput(sessionId!, nodeId!),
    enabled: !!sessionId && !!nodeId,
    staleTime: Infinity, // outputs are immutable once written
  });
}

export function useSessionFiles(sessionId: string | null) {
  return useQuery({
    queryKey: ['session-files', sessionId],
    queryFn: () => api.getSessionFiles(sessionId!),
    enabled: !!sessionId,
    staleTime: Infinity,
  });
}
