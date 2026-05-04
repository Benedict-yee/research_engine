interface Insight { title: string; description: string; supporting_data: string[]; confidence: number }
interface Props { data: Record<string, unknown> }

export function AnalysisCard({ data }: Props) {
  const insights = (data.insights as Insight[]) ?? [];
  const patterns = (data.patterns as string[]) ?? [];
  const anomalies = (data.anomalies as string[]) ?? [];

  return (
    <div className="space-y-3 text-sm">
      {insights.map((ins, i) => (
        <div key={i} className="rounded border border-gray-100 p-2.5">
          <div className="flex items-start justify-between gap-2">
            <p className="font-medium text-gray-800">{ins.title}</p>
            <span className="shrink-0 text-xs text-gray-400 font-mono">{(ins.confidence * 100).toFixed(0)}%</span>
          </div>
          <p className="mt-1 text-xs text-gray-600">{ins.description}</p>
          {ins.supporting_data?.length > 0 && (
            <ul className="mt-1 space-y-0.5">
              {ins.supporting_data.slice(0, 2).map((d, j) => (
                <li key={j} className="text-xs text-brand-600 before:content-['→_'] before:text-gray-400">{d}</li>
              ))}
            </ul>
          )}
        </div>
      ))}
      {patterns.length > 0 && (
        <div>
          <p className="text-xs font-medium text-gray-500 mb-1">Patterns</p>
          {patterns.map((p, i) => <p key={i} className="text-xs text-gray-600">• {p}</p>)}
        </div>
      )}
      {anomalies.length > 0 && (
        <div>
          <p className="text-xs font-medium text-orange-600 mb-1">Anomalies</p>
          {anomalies.map((a, i) => <p key={i} className="text-xs text-orange-700">⚠ {a}</p>)}
        </div>
      )}
    </div>
  );
}
