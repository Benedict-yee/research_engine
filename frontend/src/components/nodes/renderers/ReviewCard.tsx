interface Issue { type: string; description: string; severity: 'low' | 'medium' | 'high' }
interface Props { data: Record<string, unknown> }

const SEVERITY_COLOR = {
  high: 'bg-red-100 text-red-700',
  medium: 'bg-orange-100 text-orange-700',
  low: 'bg-gray-100 text-gray-600',
};

export function ReviewCard({ data }: Props) {
  const status = data.status as string;
  const issues = (data.issues as Issue[]) ?? [];

  return (
    <div className="space-y-2 text-sm">
      <div className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-semibold ${
        status === 'APPROVED' ? 'bg-green-100 text-green-700' : 'bg-orange-100 text-orange-700'
      }`}>
        {status === 'APPROVED' ? '✓ APPROVED' : '↩ REVISE'}
      </div>
      {issues.length > 0 && (
        <ul className="space-y-1.5">
          {issues.map((iss, i) => (
            <li key={i} className="rounded border border-gray-100 p-2">
              <div className="flex items-center gap-2 mb-0.5">
                <span className={`rounded px-1.5 py-0.5 text-xs font-medium ${SEVERITY_COLOR[iss.severity] ?? SEVERITY_COLOR.low}`}>
                  {iss.severity}
                </span>
                <span className="text-xs text-gray-500">{iss.type}</span>
              </div>
              <p className="text-xs text-gray-700">{iss.description}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
