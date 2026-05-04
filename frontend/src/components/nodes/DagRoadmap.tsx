import clsx from 'clsx';
import { DagNode } from '@/lib/api';
import { StatusIcon } from '@/components/ui/StatusIcon';

const SHORT: Record<string, string> = {
  INPUT_ANALYSIS: 'INPUT',
  KEYWORD_EXTRACTION: 'KEYWORD',
  WEB_SEARCH: 'SEARCH',
  DATA_AGGREGATION: 'AGGR',
  DATA_PROCESSING: 'PROCESS',
  ANALYSIS: 'ANALYSIS',
  VISUALIZATION: 'VIZ',
  REPORT_WRITING: 'WRITING',
  REVIEW: 'REVIEW',
};

const ORDER = [
  'INPUT_ANALYSIS', 'KEYWORD_EXTRACTION', 'WEB_SEARCH',
  'DATA_AGGREGATION', 'DATA_PROCESSING', 'ANALYSIS',
  'VISUALIZATION', 'REPORT_WRITING', 'REVIEW',
];

interface Props {
  nodes: DagNode[];
  onNodeClick?: (nodeId: string) => void;
}

export function DagRoadmap({ nodes, onNodeClick }: Props) {
  // Group by node_type, pick representative status
  const byType = new Map<string, DagNode[]>();
  for (const n of nodes) {
    const arr = byType.get(n.node_type) ?? [];
    arr.push(n);
    byType.set(n.node_type, arr);
  }

  const steps = ORDER.map((type) => {
    const group = byType.get(type) ?? [];
    const status = group.length === 0 ? 'PENDING'
      : group.some(n => n.status === 'FAILED') ? 'FAILED'
      : group.some(n => n.status === 'RUNNING') ? 'RUNNING'
      : group.some(n => n.status === 'AWAITING_APPROVAL') ? 'AWAITING_APPROVAL'
      : group.every(n => n.status === 'COMPLETED') && group.length > 0 ? 'COMPLETED'
      : 'PENDING';
    const count = group.length;
    return { type, status, count };
  });

  return (
    <div className="px-2 py-2">
      <div className="flex flex-wrap gap-1 items-center text-xs">
        {steps.map((step, i) => (
          <span key={step.type} className="flex items-center gap-0.5">
            <button
              onClick={() => {
                const node = byType.get(step.type)?.[0];
                if (node) onNodeClick?.(node.id);
              }}
              className={clsx(
                'flex items-center gap-1 rounded px-1.5 py-0.5 font-medium transition-colors',
                step.status === 'COMPLETED' && 'bg-green-100 text-green-700',
                step.status === 'RUNNING' && 'bg-blue-100 text-blue-700',
                step.status === 'AWAITING_APPROVAL' && 'bg-orange-100 text-orange-700',
                step.status === 'FAILED' && 'bg-red-100 text-red-700',
                step.status === 'PENDING' && 'bg-gray-100 text-gray-500',
              )}
            >
              <StatusIcon status={step.status as any} size="sm" />
              <span>{SHORT[step.type]}</span>
              {step.type === 'WEB_SEARCH' && step.count > 1 && (
                <span className="text-gray-400">×{step.count}</span>
              )}
            </button>
            {i < steps.length - 1 && (
              <span className="text-gray-300 mx-0.5">→</span>
            )}
          </span>
        ))}
      </div>
    </div>
  );
}
