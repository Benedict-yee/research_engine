import { useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';

interface Chart {
  chart_id: string; title: string; chart_type: string; library: string;
  reasoning: string; file_path: string | null; execution_success: boolean; error: string | null;
}
interface Props { data: Record<string, unknown>; sessionId?: string }

const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

export function VisualizationCard({ data, sessionId }: Props) {
  const charts = (data.charts as Chart[]) ?? [];
  return (
    <div className="space-y-4">
      {charts.map((chart) => (
        <ChartItem key={chart.chart_id} chart={chart} sessionId={sessionId} />
      ))}
      {charts.length === 0 && <p className="text-xs text-gray-400">No charts</p>}
    </div>
  );
}

function ChartItem({ chart, sessionId }: { chart: Chart; sessionId?: string }) {
  const [showCode, setShowCode] = useState(false);

  if (!chart.execution_success) {
    return (
      <div className="rounded border border-red-200 bg-red-50 p-3 text-xs text-red-600">
        <p className="font-medium">{chart.title} — Execution failed</p>
        <p className="mt-1 text-gray-500">{chart.error}</p>
      </div>
    );
  }

  const imgUrl = chart.file_path
    ? `${BASE}/static/viz/${sessionId}_${chart.chart_id}.png`
    : null;

  return (
    <div className="rounded border border-gray-200 overflow-hidden">
      {imgUrl && (
        <img
          src={imgUrl}
          alt={chart.title}
          className="w-full object-contain bg-white"
          style={{ maxHeight: 320 }}
        />
      )}
      <div className="px-3 py-2">
        <p className="text-sm font-medium text-gray-800">{chart.title}</p>
        <p className="text-xs text-gray-400 mt-0.5">{chart.library} · {chart.chart_type}</p>
        {chart.reasoning && <p className="text-xs text-gray-500 mt-1">{chart.reasoning}</p>}
        <button
          onClick={() => setShowCode(!showCode)}
          className="mt-2 flex items-center gap-1 text-xs text-brand-600 hover:underline"
        >
          View code {showCode ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
        </button>
      </div>
    </div>
  );
}
