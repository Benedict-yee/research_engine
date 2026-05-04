import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Download, FileText, FileType2, File } from 'lucide-react';
import { api } from '@/lib/api';

interface Props {
  sessionId: string;
}

async function downloadExport(url: string, filename: string) {
  const res = await fetch(url);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? res.statusText);
  }
  const blob = await res.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}

export function ReportView({ sessionId }: Props) {
  const [exporting, setExporting] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const { data: statusData } = useQuery({
    queryKey: ['session-status', sessionId],
    queryFn: () => api.getSessionStatus(sessionId),
  });

  const { data: reportOutput, isLoading } = useQuery({
    queryKey: ['node-output', sessionId, 'report_writing'],
    queryFn: () => api.getNodeOutput(sessionId, 'report_writing'),
    enabled: statusData?.session?.status === 'COMPLETED',
    staleTime: Infinity,
  });

  const report = (reportOutput as Record<string, unknown> | undefined)?.data as Record<string, unknown> | undefined;
  const vizOutput = useQuery({
    queryKey: ['node-output', sessionId, 'visualization'],
    queryFn: () => api.getNodeOutput(sessionId, 'visualization'),
    staleTime: Infinity,
  });
  const charts = ((vizOutput.data as Record<string, unknown> | undefined)?.data as Record<string, unknown> | undefined)?.charts as any[] ?? [];

  const handleExport = async (format: 'pdf' | 'docx' | 'markdown') => {
    setExporting(format);
    setExportError(null);
    try {
      const url = api.exportReport(sessionId, format);
      const ext = format === 'markdown' ? 'md' : format;
      await downloadExport(url, `report_${sessionId.slice(0, 8)}.${ext}`);
    } catch (e) {
      setExportError((e as Error).message);
    } finally {
      setExporting(null);
    }
  };

  if (isLoading) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-gray-400">
        <span className="animate-spin mr-2 text-brand-500">⟳</span> Loading report...
      </div>
    );
  }

  if (!report) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-gray-400">
        Report not found.
      </div>
    );
  }

  const title = statusData?.session?.name ?? statusData?.session?.query?.slice(0, 60) ?? 'Research Report';
  const BASE = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000';

  return (
    <div className="flex flex-col h-full">
      {/* Export bar */}
      <div className="shrink-0 flex items-center gap-3 border-b border-gray-200 px-6 py-3 bg-white">
        <h1 className="flex-1 text-sm font-bold text-gray-900 truncate">{title}</h1>
        <span className="text-xs text-gray-400">Export:</span>
        {(['pdf', 'docx', 'markdown'] as const).map((fmt) => (
          <button
            key={fmt}
            onClick={() => handleExport(fmt)}
            disabled={!!exporting}
            className="flex items-center gap-1.5 btn-secondary text-xs py-1.5"
          >
            {exporting === fmt ? (
              <span className="animate-spin text-xs">⟳</span>
            ) : (
              <Download size={12} />
            )}
            {fmt.toUpperCase()}
          </button>
        ))}
      </div>

      {exportError && (
        <div className="shrink-0 bg-red-50 border-b border-red-200 px-6 py-2 text-xs text-red-600">
          {exportError}
        </div>
      )}

      {/* Report body */}
      <div className="flex-1 overflow-y-auto px-8 py-8 max-w-4xl mx-auto w-full">
        {/* Introduction */}
        {Boolean(report.introduction) && (
          <section className="mb-8">
            <h2 className="text-lg font-bold text-gray-900 mb-3 pb-2 border-b border-gray-200">1. Introduction</h2>
            <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-wrap">{String(report.introduction)}</p>
          </section>
        )}

        {/* Analysis */}
        {Boolean(report.analysis) && (
          <section className="mb-8">
            <h2 className="text-lg font-bold text-gray-900 mb-3 pb-2 border-b border-gray-200">2. Analysis</h2>
            <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-wrap">{String(report.analysis)}</p>

            {/* Inline charts */}
            {charts.filter((c) => c.execution_success).map((chart) => (
              <div key={chart.chart_id} className="my-4">
                <img
                  src={`${BASE}/static/viz/${sessionId}_${chart.chart_id}.png`}
                  alt={String(chart.title)}
                  className="max-w-full rounded-lg shadow-sm border border-gray-200"
                />
                <p className="text-xs text-gray-500 mt-1 text-center">{String(chart.title)}</p>
              </div>
            ))}
          </section>
        )}

        {/* Discussion */}
        {Boolean(report.discussion) && (
          <section className="mb-8">
            <h2 className="text-lg font-bold text-gray-900 mb-3 pb-2 border-b border-gray-200">3. Discussion</h2>
            <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-wrap">{String(report.discussion)}</p>
          </section>
        )}

        {/* Conclusion */}
        {Boolean(report.conclusion) && (
          <section className="mb-8">
            <h2 className="text-lg font-bold text-gray-900 mb-3 pb-2 border-b border-gray-200">4. Conclusion</h2>
            <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-wrap">{String(report.conclusion)}</p>
          </section>
        )}

        {/* Citations */}
        {(report.citations as string[] ?? []).length > 0 && (
          <section className="mb-8">
            <h2 className="text-lg font-bold text-gray-900 mb-3 pb-2 border-b border-gray-200">References</h2>
            <ol className="space-y-1">
              {(report.citations as string[]).map((c, i) => (
                <li key={i} className="text-sm">
                  <span className="text-gray-400 mr-2">[{i + 1}]</span>
                  <a href={c} target="_blank" rel="noreferrer" className="text-brand-600 hover:underline break-all">{c}</a>
                </li>
              ))}
            </ol>
          </section>
        )}

        {Boolean(report.word_count) && (
          <p className="text-xs text-gray-400 text-right mt-4">{(report.word_count as number).toLocaleString()} words</p>
        )}
      </div>
    </div>
  );
}
