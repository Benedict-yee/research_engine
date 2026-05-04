import { useState } from 'react';
import clsx from 'clsx';
import { DagNode, api } from '@/lib/api';
import { useNodeOutput } from '@/hooks/useSessionStatus';
import { StatusBadge, StatusIcon } from '@/components/ui/StatusIcon';
import { InputAnalysisCard } from './renderers/InputAnalysisCard';
import { KeywordCard } from './renderers/KeywordCard';
import { SearchResultCard } from './renderers/SearchResultCard';
import { AggregationCard } from './renderers/AggregationCard';
import { ProcessingCard } from './renderers/ProcessingCard';
import { AnalysisCard } from './renderers/AnalysisCard';
import { VisualizationCard } from './renderers/VisualizationCard';
import { ReportDraftCard } from './renderers/ReportDraftCard';
import { ReviewCard } from './renderers/ReviewCard';
import { ChevronDown, ChevronRight, RotateCcw } from 'lucide-react';

interface Props {
  node: DagNode;
  sessionId: string;
  defaultOpen?: boolean;
  onApprove?: (nodeId: string, params?: Record<string, unknown>) => void;
  onRerun?: (nodeId: string) => void;
}

const RENDERERS: Record<string, React.ComponentType<{ data: Record<string, unknown>; sessionId?: string }>> = {
  INPUT_ANALYSIS: InputAnalysisCard,
  KEYWORD_EXTRACTION: KeywordCard,
  WEB_SEARCH: SearchResultCard,
  DATA_AGGREGATION: AggregationCard,
  DATA_PROCESSING: ProcessingCard,
  ANALYSIS: AnalysisCard,
  VISUALIZATION: VisualizationCard,
  REPORT_WRITING: ReportDraftCard,
  REVIEW: ReviewCard,
};

const NODE_LABELS: Record<string, string> = {
  INPUT_ANALYSIS: 'INPUT ANALYSIS',
  KEYWORD_EXTRACTION: 'KEYWORD EXTRACTION',
  WEB_SEARCH: 'WEB SEARCH',
  DATA_AGGREGATION: 'DATA AGGREGATION',
  DATA_PROCESSING: 'DATA PROCESSING',
  ANALYSIS: 'ANALYSIS',
  VISUALIZATION: 'VISUALIZATION',
  REPORT_WRITING: 'REPORT WRITING',
  REVIEW: 'REVIEW',
};

export function NodeOutputCard({ node, sessionId, defaultOpen, onApprove, onRerun }: Props) {
  const isCompleted = node.status === 'COMPLETED';
  const isAwaiting = node.status === 'AWAITING_APPROVAL';
  const isFailed = node.status === 'FAILED';
  const hasOutput = isCompleted || isAwaiting || isFailed;

  const [open, setOpen] = useState(defaultOpen ?? (isCompleted || isAwaiting));
  const [overrideText, setOverrideText] = useState('');

  const { data: output } = useNodeOutput(hasOutput ? sessionId : null, hasOutput ? node.id : null);
  const outputData = (output as Record<string, unknown> | undefined)?.data as Record<string, unknown> | undefined;

  const Renderer = RENDERERS[node.node_type];
  const label = NODE_LABELS[node.node_type] ?? node.node_type;

  return (
    <div
      className={clsx(
        'node-card mb-2 mx-3 overflow-hidden',
        isAwaiting && 'border-orange-300 ring-1 ring-orange-200',
        isFailed && 'border-red-200',
      )}
    >
      {/* Header */}
      <button
        onClick={() => setOpen(!open)}
        className={clsx(
          'flex w-full items-center gap-2 px-3 py-2.5 text-left',
          isAwaiting ? 'bg-orange-50' : 'bg-gray-50',
          'hover:bg-opacity-80 transition-colors',
        )}
      >
        {open ? <ChevronDown size={14} className="text-gray-400 shrink-0" /> : <ChevronRight size={14} className="text-gray-400 shrink-0" />}
        <span className="flex-1 text-xs font-semibold text-gray-700 tracking-wide">{label}</span>
        {node.version > 1 && (
          <span className="text-xs text-gray-400">v{node.version}</span>
        )}
        <StatusBadge status={node.status} />
      </button>

      {/* Running spinner */}
      {node.status === 'RUNNING' && (
        <div className="flex items-center gap-2 px-3 py-2 bg-blue-50">
          <span className="text-blue-500 animate-spin text-sm">⟳</span>
          <span className="text-xs text-blue-600">Running...</span>
        </div>
      )}

      {/* Content */}
      {open && outputData && Renderer && (
        <div className="px-3 py-2.5">
          <Renderer data={outputData} sessionId={sessionId} />
        </div>
      )}

      {/* AWAITING_APPROVAL actions */}
      {isAwaiting && open && (
        <div className="border-t border-orange-200 bg-orange-50 px-3 py-3 space-y-2">
          <p className="text-xs font-medium text-orange-700">Review and choose whether to proceed</p>
          <textarea
            value={overrideText}
            onChange={(e) => setOverrideText(e.target.value)}
            placeholder="Parameter overrides (JSON, optional)&#10;e.g. {&quot;keywords&quot;: [&quot;new keyword&quot;]}"
            className="input-base text-xs font-mono resize-none h-16"
          />
          <div className="flex gap-2">
            <button
              onClick={() => onApprove?.(node.id)}
              className="btn-primary text-xs py-1.5"
            >
              Proceed as-is
            </button>
            <button
              onClick={() => {
                try {
                  const params = overrideText ? JSON.parse(overrideText) : {};
                  onApprove?.(node.id, params);
                } catch {
                  alert('Please enter valid JSON');
                }
              }}
              className="btn-secondary text-xs py-1.5"
              disabled={!overrideText}
            >
              Proceed with overrides
            </button>
          </div>
        </div>
      )}

      {/* Failed rerun */}
      {isFailed && (
        <div className="border-t border-red-200 bg-red-50 px-3 py-2 flex items-center gap-2">
          <p className="flex-1 text-xs text-red-600">Node execution failed</p>
          <button
            onClick={() => onRerun?.(node.id)}
            className="flex items-center gap-1 rounded border border-red-300 bg-white px-2 py-1 text-xs text-red-600 hover:bg-red-50 transition-colors"
          >
            <RotateCcw size={11} /> Retry
          </button>
        </div>
      )}
    </div>
  );
}
