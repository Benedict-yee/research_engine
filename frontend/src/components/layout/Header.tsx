import { Menu, PanelRight, MessageSquare } from 'lucide-react';

interface Props {
  onToggleSidebar: () => void;
  onToggleOutputs: () => void;
  onToggleChat?: () => void;
}

export function Header({ onToggleSidebar, onToggleOutputs, onToggleChat }: Props) {
  return (
    <header className="flex h-12 items-center justify-between border-b border-gray-200 bg-white px-3 shrink-0 z-10">
      <div className="flex items-center gap-3">
        <button
          onClick={onToggleSidebar}
          className="rounded p-1.5 text-gray-500 hover:bg-gray-100 transition-colors"
          title="Toggle sidebar"
        >
          <Menu size={18} />
        </button>
        <span className="text-sm font-semibold text-gray-800 tracking-tight">Research Engine</span>
      </div>
      <div className="flex items-center gap-1">
        <button
          onClick={onToggleOutputs}
          className="flex items-center gap-1.5 rounded px-2 py-1.5 text-xs text-gray-500 hover:bg-gray-100 transition-colors"
          title="Toggle outputs sidebar"
        >
          <PanelRight size={15} />
          <span>Outputs</span>
        </button>
        {onToggleChat && (
          <button
            onClick={onToggleChat}
            className="flex items-center gap-1.5 rounded px-2 py-1.5 text-xs text-gray-500 hover:bg-gray-100 transition-colors"
            title="AI Assistant"
          >
            <MessageSquare size={15} />
            <span>Assistant</span>
          </button>
        )}
      </div>
    </header>
  );
}
