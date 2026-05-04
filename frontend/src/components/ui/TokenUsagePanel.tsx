import { useTokenUsage } from '@/hooks/useSessionStatus';

const MAX_COST = parseFloat(process.env.NEXT_PUBLIC_MAX_COST_USD ?? '1.0');

interface Props {
  sessionId: string | null;
}

export function TokenUsagePanel({ sessionId }: Props) {
  const { data } = useTokenUsage(sessionId);

  const input = data?.total_input_tokens ?? 0;
  const output = data?.total_output_tokens ?? 0;
  const cost = data?.total_cost_usd ?? 0;
  const pct = Math.min((cost / MAX_COST) * 100, 100);

  const barColor = pct >= 100 ? 'bg-red-500' : pct >= 80 ? 'bg-orange-400' : 'bg-brand-500';

  return (
    <div className="border-t border-gray-200 px-3 py-3 text-xs text-gray-600">
      <p className="mb-1.5 font-medium text-gray-700">Token Usage</p>
      <div className="grid grid-cols-2 gap-x-2 mb-2">
        <span>Input</span>
        <span className="text-right font-mono">{input.toLocaleString()}</span>
        <span>Output</span>
        <span className="text-right font-mono">{output.toLocaleString()}</span>
      </div>
      <div className="flex items-center justify-between mb-1">
        <span>Cost</span>
        <span className="font-mono font-medium text-gray-800">
          ${cost.toFixed(4)} / ${MAX_COST.toFixed(2)}
        </span>
      </div>
      <div className="h-1.5 w-full rounded-full bg-gray-200 overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${barColor}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <p className="mt-1 text-right text-gray-400">{pct.toFixed(1)}%</p>
    </div>
  );
}
