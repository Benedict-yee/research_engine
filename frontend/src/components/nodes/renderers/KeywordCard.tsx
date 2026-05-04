interface Keyword { keyword: string; intent: string; priority: string }
interface Props { data: Record<string, unknown> }

const PRIORITY_COLOR: Record<string, string> = {
  high: 'bg-red-100 text-red-700',
  medium: 'bg-yellow-100 text-yellow-700',
  low: 'bg-gray-100 text-gray-600',
};

export function KeywordCard({ data }: Props) {
  const keywords = (data.keywords as Keyword[]) ?? [];
  return (
    <ul className="space-y-1.5">
      {keywords.map((kw, i) => (
        <li key={i} className="flex items-start gap-2 text-sm">
          <span className="mt-0.5 font-mono text-brand-600">•</span>
          <div>
            <span className="font-medium text-gray-800">{kw.keyword}</span>
            <span className={`ml-2 rounded-full px-1.5 py-0.5 text-xs ${PRIORITY_COLOR[kw.priority] ?? PRIORITY_COLOR.low}`}>
              {kw.priority}
            </span>
            {kw.intent && <p className="text-xs text-gray-500 mt-0.5">{kw.intent}</p>}
          </div>
        </li>
      ))}
    </ul>
  );
}
