interface Props { data: Record<string, unknown> }

export function ReportDraftCard({ data }: Props) {
  const sections = [
    { label: 'Introduction', key: 'introduction' },
    { label: 'Analysis', key: 'analysis' },
    { label: 'Discussion', key: 'discussion' },
    { label: 'Conclusion', key: 'conclusion' },
  ];
  const wordCount = data.word_count as number;

  return (
    <div className="space-y-2 text-sm">
      {wordCount > 0 && (
        <p className="text-xs text-gray-400 text-right">{wordCount.toLocaleString()} words</p>
      )}
      {sections.map(({ label, key }) => {
        const text = data[key] as string;
        if (!text) return null;
        return (
          <div key={key} className="rounded bg-gray-50 p-2.5">
            <p className="text-xs font-semibold text-gray-500 mb-1">{label}</p>
            <p className="text-xs text-gray-700 line-clamp-4">{text}</p>
          </div>
        );
      })}
      {(data.citations as string[] ?? []).length > 0 && (
        <div>
          <p className="text-xs font-semibold text-gray-500 mb-1">References ({(data.citations as string[]).length})</p>
          {(data.citations as string[]).slice(0, 3).map((c, i) => (
            <a key={i} href={c} target="_blank" rel="noreferrer"
              className="block text-xs text-brand-600 hover:underline truncate">{c}</a>
          ))}
        </div>
      )}
    </div>
  );
}
