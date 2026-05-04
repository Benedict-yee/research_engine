import clsx from 'clsx';

type Status = 'PENDING' | 'RUNNING' | 'AWAITING_APPROVAL' | 'COMPLETED' | 'FAILED';

const CONFIG: Record<Status, { icon: string; color: string }> = {
  PENDING:           { icon: '○',  color: 'text-gray-400' },
  RUNNING:           { icon: '⟳',  color: 'text-blue-500 animate-spin' },
  AWAITING_APPROVAL: { icon: '⏸',  color: 'text-orange-500' },
  COMPLETED:         { icon: '✓',  color: 'text-green-600' },
  FAILED:            { icon: '✕',  color: 'text-red-500' },
};

export function StatusIcon({ status, size = 'sm' }: { status: Status; size?: 'sm' | 'md' }) {
  const { icon, color } = CONFIG[status] ?? CONFIG.PENDING;
  return (
    <span className={clsx('font-bold select-none', color, size === 'md' ? 'text-base' : 'text-xs')}>
      {icon}
    </span>
  );
}

export function StatusBadge({ status }: { status: Status }) {
  const BADGE: Record<Status, string> = {
    PENDING:           'bg-gray-100 text-gray-600',
    RUNNING:           'bg-blue-100 text-blue-700',
    AWAITING_APPROVAL: 'bg-orange-100 text-orange-700',
    COMPLETED:         'bg-green-100 text-green-700',
    FAILED:            'bg-red-100 text-red-700',
  };
  const LABELS: Record<Status, string> = {
    PENDING:           'PENDING',
    RUNNING:           'RUNNING',
    AWAITING_APPROVAL: 'AWAITING APPROVAL',
    COMPLETED:         'COMPLETED',
    FAILED:            'FAILED',
  };
  return (
    <span className={clsx('status-badge', BADGE[status] ?? BADGE.PENDING)}>
      <StatusIcon status={status} />
      {LABELS[status]}
    </span>
  );
}
