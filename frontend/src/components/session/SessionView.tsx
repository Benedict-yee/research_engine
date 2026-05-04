import { useEffect, useRef, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import clsx from 'clsx';
import { CheckCircle, AlertCircle } from 'lucide-react';
import { useRouter } from 'next/router';
import { api, DagNode } from '@/lib/api';
import { useSessionStatus } from '@/hooks/useSessionStatus';
import { useSessionStream, StreamEvent } from '@/hooks/useSessionStream';
import { DagRoadmap } from '@/components/nodes/DagRoadmap';
import { NodeOutputCard } from '@/components/nodes/NodeOutputCard';
import { StatusBadge } from '@/components/ui/StatusIcon';

interface Props {
  sessionId: string;
}

const FAILURE_MSG: Record<string, string> = {
  BUDGET_EXCEEDED: 'Budget exceeded — check MAX_COST_USD setting',
  TIMEOUT: 'Session timed out',
  NODE_FAILED: 'Node execution failed',
};

export function SessionView({ sessionId }: Props) {
  const router = useRouter();
  const qc = useQueryClient();
  const feedRef = useRef<HTMLDivElement>(null);
  const [wsConnected, setWsConnected] = useState(true);
  const [lastEvent, setLastEvent] = useState<StreamEvent | null>(null);

  const { data: statusData } = useSessionStatus(sessionId);
  const session = statusData?.session;
  const nodes: DagNode[] = statusData?.nodes ?? [];

  // WebSocket
  useSessionStream(sessionId, {
    onEvent: (e) => {
      setLastEvent(e);
      setWsConnected(true);
      qc.invalidateQueries({ queryKey: ['session-status', sessionId] });
    },
  });

  const approveMut = useMutation({
    mutationFn: ({ nodeId, params }: { nodeId: string; params?: Record<string, unknown> }) =>
      api.approveNode(sessionId, nodeId, params),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['session-status', sessionId] }),
  });

  const rerunMut = useMutation({
    mutationFn: (nodeId: string) => api.rerunNode(sessionId, nodeId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['session-status', sessionId] }),
  });

  // Auto-scroll when new node completes
  useEffect(() => {
    if (lastEvent?.event === 'node_completed' || lastEvent?.event === 'node_awaiting_approval') {
      feedRef.current?.scrollTo({ top: feedRef.current.scrollHeight, behavior: 'smooth' });
    }
  }, [lastEvent]);

  if (!session) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-gray-400">
        <span className="animate-spin mr-2 text-brand-500">⟳</span> Loading...
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      {/* Session header */}
      <div className="shrink-0 border-b border-gray-100 px-5 py-3 flex items-center gap-3">
        <div className="flex-1 min-w-0">
          <p className="text-xs text-gray-400">Session</p>
          <h2 className="text-sm font-semibold text-gray-800 truncate">
            {session.name ?? session.query?.slice(0, 60)}
          </h2>
        </div>
        <StatusBadge status={session.status} />
        {session.status === 'COMPLETED' && (
          <button
            onClick={() => router.push(`/sessions/${sessionId}/report`)}
            className="btn-primary text-xs py-1.5"
          >
            View Report
          </button>
        )}
      </div>

      {/* Banner */}
      {session.status === 'COMPLETED' && (
        <div className="shrink-0 flex items-center gap-2 bg-green-50 border-b border-green-200 px-5 py-2 text-sm text-green-700">
          <CheckCircle size={15} />
          Analysis complete.
          <button onClick={() => router.push(`/sessions/${sessionId}/report`)} className="ml-auto underline text-xs">
            View final report →
          </button>
        </div>
      )}
      {session.status === 'FAILED' && (
        <div className="shrink-0 flex items-center gap-2 bg-red-50 border-b border-red-200 px-5 py-2 text-sm text-red-700">
          <AlertCircle size={15} />
          {FAILURE_MSG[session.failure_reason ?? ''] ?? 'Session failed'}
        </div>
      )}
      {!wsConnected && (
        <div className="shrink-0 bg-yellow-50 border-b border-yellow-200 px-5 py-1.5 text-xs text-yellow-700">
          WebSocket disconnected — polling every 3 seconds
        </div>
      )}

      {/* DAG progress bar */}
      <div className="shrink-0 border-b border-gray-100 px-5 py-2">
        <DagRoadmap nodes={nodes} />
      </div>

      {/* Node output feed */}
      <div ref={feedRef} className="flex-1 overflow-y-auto py-3">
        {nodes.length === 0 && (
          <div className="flex items-center justify-center h-32 text-sm text-gray-400">
            Initializing DAG...
          </div>
        )}
        {nodes
          .filter((n) => n.status !== 'PENDING')
          .map((node) => (
            <NodeOutputCard
              key={node.id}
              node={node}
              sessionId={sessionId}
              defaultOpen={node.status === 'AWAITING_APPROVAL' || node.status === 'RUNNING'}
              onApprove={(nodeId, params) => approveMut.mutate({ nodeId, params })}
              onRerun={(nodeId) => rerunMut.mutate(nodeId)}
            />
          ))}
      </div>
    </div>
  );
}
