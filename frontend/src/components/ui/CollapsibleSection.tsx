import { useState, ReactNode } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';
import clsx from 'clsx';

interface Props {
  label: string;
  defaultOpen?: boolean;
  children: ReactNode;
  badge?: ReactNode;
  className?: string;
}

export function CollapsibleSection({ label, defaultOpen = false, children, badge, className }: Props) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className={clsx('border-b border-gray-100 last:border-0', className)}>
      <button
        onClick={() => setOpen(!open)}
        className="flex w-full items-center justify-between px-3 py-2.5 text-left hover:bg-gray-50 transition-colors"
      >
        <span className="flex items-center gap-1.5 text-sm font-medium text-gray-700">
          {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          {label}
        </span>
        {badge}
      </button>
      {open && <div className="pb-2">{children}</div>}
    </div>
  );
}
