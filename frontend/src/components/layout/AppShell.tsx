import { useState, ReactNode, useEffect } from 'react';
import dynamic from 'next/dynamic';
import { useCopilotReadable, useCopilotAction } from '@copilotkit/react-core';
import { Header } from './Header';
import { Sidebar } from './Sidebar';
import { OutputsSidebar } from './OutputsSidebar';
import { DagNode, api } from '@/lib/api';
import { useSessionStatus } from '@/hooks/useSessionStatus';
import { useQueryClient } from '@tanstack/react-query';

// CopilotSidebar uses useLayoutEffect — disable SSR
const CopilotSidebar = dynamic(
  () => import('@copilotkit/react-ui').then((m) => ({ default: m.CopilotSidebar })),
  { ssr: false },
);

interface Props {
  children: ReactNode;
  sessionId?: string;
}

export function AppShell({ children, sessionId }: Props) {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [outputsOpen, setOutputsOpen] = useState(false);
  const qc = useQueryClient();

  const { data: statusData } = useSessionStatus(sessionId ?? null);
  const session = statusData?.session;
  const nodes: DagNode[] = statusData?.nodes ?? [];
  const awaitingNode = nodes.find((n) => n.status === 'AWAITING_APPROVAL');

  // Share session context with CopilotKit
  useCopilotReadable({
    description: 'Current session status',
    value: session
      ? {
          sessionId: session.id,
          query: session.query,
          status: session.status,
          currentNode: nodes.find((n) => n.status === 'RUNNING')?.node_type ?? null,
          completedNodes: nodes.filter((n) => n.status === 'COMPLETED').map((n) => n.id),
          awaitingApproval: awaitingNode?.id ?? null,
        }
      : null,
  });

  useCopilotReadable({
    description: 'Node awaiting approval',
    value: awaitingNode ?? null,
    available: awaitingNode ? 'enabled' : 'disabled',
  });

  useCopilotAction({
    name: 'approveNode',
    description: 'Approve the pending node and continue DAG execution',
    parameters: [
      { name: 'overrides', type: 'object', description: 'Node parameter overrides (optional)', required: false },
    ],
    handler: async ({ overrides }) => {
      if (!sessionId || !awaitingNode) return 'No node awaiting approval';
      await api.approveNode(sessionId, awaitingNode.id, overrides as Record<string, unknown>);
      qc.invalidateQueries({ queryKey: ['session-status', sessionId] });
      return 'Approved';
    },
  });

  useCopilotAction({
    name: 'rerunNode',
    description: 'Rerun a specific node',
    parameters: [
      { name: 'nodeId', type: 'string', description: 'Node ID to rerun' },
      { name: 'params', type: 'object', description: 'Override parameters' },
    ],
    handler: async ({ nodeId, params }) => {
      if (!sessionId) return 'No session';
      const res = await api.rerunNode(sessionId, nodeId as string, params as Record<string, unknown>);
      qc.invalidateQueries({ queryKey: ['session-status', sessionId] });
      return `Rerun started: ${res.new_node_id}`;
    },
  });

  useCopilotAction({
    name: 'exportReport',
    description: 'Export the completed report in the specified format',
    parameters: [
      { name: 'format', type: 'string', description: 'pdf | docx | markdown' },
    ],
    handler: async ({ format }) => {
      if (!sessionId) return 'No session';
      const url = api.exportReport(sessionId, format as 'pdf' | 'docx' | 'markdown');
      window.open(url, '_blank');
      return `${format} download started`;
    },
  });

  return (
    <CopilotSidebar
      defaultOpen={false}
      labels={{
        title: 'Research Assistant',
        initial: "I'll help with your report. You can check progress or adjust keywords here.",
      }}
    >
      <div className="flex h-screen overflow-hidden bg-white">
        <Sidebar isOpen={sidebarOpen} currentSessionId={sessionId} />

        <div className="flex flex-1 flex-col overflow-hidden">
          <Header
            onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
            onToggleOutputs={() => setOutputsOpen(!outputsOpen)}
          />
          <main className="flex flex-1 overflow-hidden">
            <div className="flex-1 overflow-hidden">{children}</div>
            {sessionId && (
              <OutputsSidebar
                isOpen={outputsOpen}
                nodes={nodes}
                sessionId={sessionId}
                onApprove={(nodeId, params) => {
                  api.approveNode(sessionId, nodeId, params).then(() =>
                    qc.invalidateQueries({ queryKey: ['session-status', sessionId] }),
                  );
                }}
                onRerun={(nodeId) => {
                  api.rerunNode(sessionId, nodeId).then(() =>
                    qc.invalidateQueries({ queryKey: ['session-status', sessionId] }),
                  );
                }}
              />
            )}
          </main>
        </div>
      </div>
    </CopilotSidebar>
  );
}
