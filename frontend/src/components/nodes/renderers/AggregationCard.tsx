interface Source { node_id: string; keyword: string; result_count: number }
interface Props { data: Record<string, unknown> }

export function AggregationCard({ data }: Props) {
  const sources = (data.sources as Source[]) ?? [];
  const text = data.merged_text as string ?? '';
  return (
    <div className="space-y-2 text-sm">
      <div className="grid grid-cols-2 gap-1">
        {sources.map((s) => (
          <div key={s.node_id} className="rounded bg-gray-50 px-2 py-1 text-xs">
            <span className="font-medium text-gray-700">{s.keyword}</span>
            <span className="ml-1 text-gray-400">({s.result_count})</span>
          </div>
        ))}
      </div>
      {text && (
        <p className="text-xs text-gray-500 line-clamp-3 bg-gray-50 rounded p-2">{text.slice(0, 300)}…</p>
      )}
    </div>
  );
}
