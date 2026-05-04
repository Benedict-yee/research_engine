import { useRef } from 'react';
import clsx from 'clsx';
import { DagNode } from '@/lib/api';
import { CollapsibleSection } from '@/components/ui/CollapsibleSection';
import { DagRoadmap } from '@/components/nodes/DagRoadmap';
import { NodeOutputCard } from '@/components/nodes/NodeOutputCard';
import { StatusIcon } from '@/components/ui/StatusIcon';

interface Props {
  isOpen: boolean;
  nodes: DagNode[];
  sessionId: string;
  onApprove?: (nodeId: string, params?: Record<string, unknown>) => void;
  onRerun?: (nodeId: string) => void;
}

export function OutputsSidebar({ isOpen, nodes, sessionId, onApprove, onRerun }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);

  const relevantNodes = nodes.filter(
    (n) => n.status !== 'PENDING' || nodes.every((x) => x.status === 'PENDING'),
  );

  return (
    <aside
      className={clsx(
        'sidebar-transition flex flex-col border-l border-gray-200 bg-white overflow-hidden',
        isOpen ? 'w-72' : 'w-0',
      )}
    >
      {isOpen && (
        <div ref={scrollRef} className="flex flex-1 flex-col overflow-y-auto">
          <CollapsibleSection label="Roadmap" defaultOpen>
            <DagRoadmap nodes={nodes} />
          </CollapsibleSection>

          {/* Node output sections */}
          {nodes.map((node) => {
            const hasContent = ['COMPLETED', 'AWAITING_APPROVAL', 'FAILED', 'RUNNING'].includes(node.status);
            return (
              <CollapsibleSection
                key={node.id}
                label={node.node_type.replace(/_/g, ' ')}
                defaultOpen={node.status === 'COMPLETED' || node.status === 'AWAITING_APPROVAL'}
                badge={<StatusIcon status={node.status as any} size="sm" />}
              >
                {hasContent ? (
                  <NodeOutputCard
                    node={node}
                    sessionId={sessionId}
                    defaultOpen
                    onApprove={onApprove}
                    onRerun={onRerun}
                  />
                ) : (
                  <p className="px-3 py-1 text-xs text-gray-400">Pending</p>
                )}
              </CollapsibleSection>
            );
          })}
        </div>
      )}
    </aside>
  );
}
