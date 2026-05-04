interface Transform { type: string; description: string; reasoning: string; before: unknown; after: unknown }
interface Props { data: Record<string, unknown> }

const TYPE_COLOR: Record<string, string> = {
  cleaning: 'bg-blue-100 text-blue-700',
  normalization: 'bg-purple-100 text-purple-700',
  filtering: 'bg-orange-100 text-orange-700',
  enrichment: 'bg-green-100 text-green-700',
};

export function ProcessingCard({ data }: Props) {
  const transforms = (data.transformations as Transform[]) ?? [];
  return (
    <div className="space-y-2 text-sm">
      {transforms.map((t, i) => (
        <div key={i} className="rounded border border-gray-100 p-2 space-y-1">
          <div className="flex items-center gap-2">
            <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${TYPE_COLOR[t.type] ?? 'bg-gray-100 text-gray-600'}`}>
              {t.type}
            </span>
            <span className="text-gray-700 text-xs">{t.description}</span>
          </div>
          <p className="text-xs text-gray-500 italic">{t.reasoning}</p>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div className="rounded bg-red-50 p-1.5">
              <p className="text-gray-400 mb-0.5">before</p>
              <p className="text-gray-700 line-clamp-2">{String(t.before).slice(0, 100)}</p>
            </div>
            <div className="rounded bg-green-50 p-1.5">
              <p className="text-gray-400 mb-0.5">after</p>
              <p className="text-gray-700 line-clamp-2">{String(t.after).slice(0, 100)}</p>
            </div>
          </div>
        </div>
      ))}
      {transforms.length === 0 && <p className="text-xs text-gray-400">No transformations</p>}
    </div>
  );
}
