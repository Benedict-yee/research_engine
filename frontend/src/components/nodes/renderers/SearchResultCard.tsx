interface Result { title: string; summary: string; url: string; source_type?: string; confidence?: number }
interface Props { data: Record<string, unknown> }

export function SearchResultCard({ data }: Props) {
  const keyword = data.keyword as string;
  const results = (data.results as Result[]) ?? [];
  return (
    <div className="space-y-2 text-sm">
      {keyword && <p className="font-medium text-brand-700">"{keyword}"</p>}
      {results.map((r, i) => (
        <div key={i} className="rounded border border-gray-100 bg-gray-50 p-2">
          <a href={r.url} target="_blank" rel="noreferrer"
            className="font-medium text-brand-600 hover:underline line-clamp-1">
            {r.title}
          </a>
          <p className="mt-0.5 text-xs text-gray-600 line-clamp-2">{r.summary}</p>
          {r.source_type && (
            <span className="mt-1 inline-block rounded bg-gray-200 px-1.5 py-0.5 text-xs text-gray-500">{r.source_type}</span>
          )}
        </div>
      ))}
      {results.length === 0 && <p className="text-gray-400 text-xs">No results</p>}
    </div>
  );
}
