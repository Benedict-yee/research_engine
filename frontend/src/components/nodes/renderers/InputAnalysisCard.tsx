interface Props { data: Record<string, unknown> }

export function InputAnalysisCard({ data }: Props) {
  const topics = (data.detected_topics as string[]) ?? [];
  const dc = (data.data_characteristics as Record<string, unknown>) ?? {};
  return (
    <div className="space-y-2 text-sm">
      {Boolean(data.query_summary) && (
        <p className="text-gray-700"><span className="font-medium">Summary: </span>{String(data.query_summary)}</p>
      )}
      {Boolean(data.user_intent) && (
        <p className="text-gray-600"><span className="font-medium">Intent: </span>{String(data.user_intent)}</p>
      )}
      {topics.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {topics.map((t) => (
            <span key={t} className="rounded-full bg-brand-100 px-2 py-0.5 text-xs text-brand-700">{t}</span>
          ))}
        </div>
      )}
      {Boolean(dc.estimated_complexity) && (
        <p className="text-xs text-gray-500">Complexity: {String(dc.estimated_complexity)}</p>
      )}
    </div>
  );
}
