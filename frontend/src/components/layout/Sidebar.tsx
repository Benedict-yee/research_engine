import { useState, useRef } from 'react';
import { useRouter } from 'next/router';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import clsx from 'clsx';
import { Plus, Search, File, MoreHorizontal, Pencil, Trash2, FileText, BarChart2, X } from 'lucide-react';
import { api, Session, SessionFile } from '@/lib/api';
import { CollapsibleSection } from '@/components/ui/CollapsibleSection';
import { TokenUsagePanel } from '@/components/ui/TokenUsagePanel';

interface Props {
  isOpen: boolean;
  currentSessionId?: string;
}

export function Sidebar({ isOpen, currentSessionId }: Props) {
  const router = useRouter();
  const qc = useQueryClient();
  const [search, setSearch] = useState('');
  const [showSearch, setShowSearch] = useState(false);

  const { data: sessions = [] } = useQuery({
    queryKey: ['sessions', search],
    queryFn: () => api.listSessions(search || undefined),
    refetchInterval: 5000,
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => api.deleteSession(id),
    onSuccess: (_, id) => {
      qc.invalidateQueries({ queryKey: ['sessions'] });
      if (currentSessionId === id) router.push('/');
    },
  });

  return (
    <aside
      className={clsx(
        'sidebar-transition flex flex-col border-r border-gray-200 bg-gray-50 overflow-hidden',
        isOpen ? 'w-56' : 'w-0',
      )}
    >
      {isOpen && (
        <div className="flex flex-1 flex-col overflow-hidden">
          {/* Top actions */}
          <div className="p-2 space-y-1 border-b border-gray-200">
            <button
              onClick={() => router.push('/')}
              className="flex w-full items-center gap-2 rounded-lg bg-brand-600 px-3 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors"
            >
              <Plus size={15} />
              New Session
            </button>
            <button
              onClick={() => setShowSearch(!showSearch)}
              className="flex w-full items-center gap-2 rounded-lg px-3 py-1.5 text-sm text-gray-600 hover:bg-gray-100 transition-colors"
            >
              <Search size={14} />
              Search
            </button>
            {showSearch && (
              <input
                autoFocus
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search sessions..."
                className="input-base text-xs"
              />
            )}
          </div>

          {/* Scrollable content */}
          <div className="flex-1 overflow-y-auto">
            <CollapsibleSection label="Sessions" defaultOpen>
              {sessions.length === 0 ? (
                <p className="px-3 py-2 text-xs text-gray-400">No sessions</p>
              ) : (
                sessions.map((s) => (
                  <SessionItem
                    key={s.id}
                    session={s}
                    isActive={s.id === currentSessionId}
                    onDelete={() => {
                      if (confirm('Delete this session?')) deleteMut.mutate(s.id);
                    }}
                  />
                ))
              )}
            </CollapsibleSection>

            {currentSessionId && (
              <FilesSection sessionId={currentSessionId} />
            )}
          </div>

          {/* Token panel — pinned bottom */}
          <TokenUsagePanel sessionId={currentSessionId ?? null} />
        </div>
      )}
    </aside>
  );
}

function SessionItem({ session, isActive, onDelete }: {
  session: Session; isActive: boolean; onDelete: () => void;
}) {
  const router = useRouter();
  const qc = useQueryClient();
  const [menu, setMenu] = useState(false);
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(session.name ?? session.query?.slice(0, 40) ?? 'Untitled');
  const inputRef = useRef<HTMLInputElement>(null);

  const renameMut = useMutation({
    mutationFn: (n: string) => api.patchSession(session.id, n),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['sessions'] }),
  });

  const STATUS_DOT: Record<string, string> = {
    RUNNING: 'bg-blue-400 animate-pulse',
    COMPLETED: 'bg-green-400',
    FAILED: 'bg-red-400',
    PENDING: 'bg-gray-300',
  };

  return (
    <div
      className={clsx(
        'group relative flex items-center px-3 py-1.5 text-xs cursor-pointer hover:bg-gray-100 transition-colors',
        isActive && 'bg-brand-50 text-brand-700 font-medium',
      )}
      onClick={() => !editing && router.push(`/sessions/${session.id}`)}
    >
      <span className={clsx('mr-2 h-1.5 w-1.5 shrink-0 rounded-full', STATUS_DOT[session.status] ?? 'bg-gray-300')} />
      {editing ? (
        <input
          ref={inputRef}
          value={name}
          onChange={(e) => setName(e.target.value)}
          onBlur={() => { setEditing(false); renameMut.mutate(name); }}
          onKeyDown={(e) => { if (e.key === 'Enter') { setEditing(false); renameMut.mutate(name); } if (e.key === 'Escape') setEditing(false); }}
          className="flex-1 rounded border border-brand-300 px-1 py-0.5 text-xs outline-none"
          onClick={(e) => e.stopPropagation()}
          autoFocus
        />
      ) : (
        <span className="flex-1 truncate">{name}</span>
      )}
      <button
        onClick={(e) => { e.stopPropagation(); setMenu(!menu); }}
        className="ml-1 rounded p-0.5 opacity-0 group-hover:opacity-100 hover:bg-gray-200 transition-opacity"
      >
        <MoreHorizontal size={12} />
      </button>
      {menu && (
        <div className="absolute right-0 top-6 z-30 w-32 rounded-lg border border-gray-200 bg-white shadow-lg text-xs"
          onClick={(e) => e.stopPropagation()}>
          <button
            onClick={() => { setMenu(false); setEditing(true); }}
            className="flex w-full items-center gap-2 px-3 py-2 hover:bg-gray-50 transition-colors"
          >
            <Pencil size={11} /> Rename
          </button>
          <button
            onClick={() => { setMenu(false); onDelete(); }}
            className="flex w-full items-center gap-2 px-3 py-2 text-red-600 hover:bg-red-50 transition-colors"
          >
            <Trash2 size={11} /> Delete
          </button>
        </div>
      )}
    </div>
  );
}

function FilesSection({ sessionId }: { sessionId: string }) {
  const { data: files = [] } = useQuery<SessionFile[]>({
    queryKey: ['session-files', sessionId],
    queryFn: () => api.getSessionFiles(sessionId),
    staleTime: Infinity,
  });

  if (files.length === 0) return null;

  const INTENT_ICON: Record<string, React.ReactNode> = {
    DATA_SOURCE: <BarChart2 size={11} className="text-blue-500" />,
    FORMAT_REFERENCE: <FileText size={11} className="text-purple-500" />,
    CONTENT_INCLUDE: <File size={11} className="text-green-500" />,
    BACKGROUND_CONTEXT: <File size={11} className="text-gray-400" />,
  };

  return (
    <CollapsibleSection label="Files" defaultOpen={false}>
      {files.map((f) => (
        <div key={f.id} className="px-3 py-1.5 group">
          <div className="flex items-center gap-1.5 text-xs text-gray-700">
            {INTENT_ICON[f.intent] ?? <File size={11} />}
            <span className="truncate">{f.filename}</span>
          </div>
          {f.user_comment && (
            <p className="mt-0.5 text-xs text-gray-400 truncate pl-4">"{f.user_comment}"</p>
          )}
        </div>
      ))}
    </CollapsibleSection>
  );
}
