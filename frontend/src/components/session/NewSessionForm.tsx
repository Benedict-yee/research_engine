import { useState, useRef } from 'react';
import { useRouter } from 'next/router';
import { useMutation } from '@tanstack/react-query';
import { FileText, BarChart2, Image, Paperclip, X, Send, ChevronDown, AlertCircle } from 'lucide-react';
import { api, FileUpload } from '@/lib/api';

const INTENT_OPTIONS = [
  { value: 'FORMAT_REFERENCE', label: 'Format Reference', tooltip: 'Use the structure/style of this file as a reference. Content will not be included in the report.' },
  { value: 'CONTENT_INCLUDE', label: 'Include Content', tooltip: 'Directly include the key content of this file in the report.' },
  { value: 'DATA_SOURCE', label: 'Data Analysis', tooltip: 'Use numeric/tabular data for analysis.' },
  { value: 'BACKGROUND_CONTEXT', label: 'Background Context', tooltip: 'Use as background knowledge without direct citation.' },
];

interface FileRow {
  file: File;
  intent: string;
  comment: string;
}

const FILE_BUTTONS = [
  { label: 'Documents', icon: FileText, accept: '.pdf,.docx,.doc,.txt,.md', defaultIntent: 'FORMAT_REFERENCE' },
  { label: 'Data', icon: BarChart2, accept: '.csv,.xlsx,.xls,.json', defaultIntent: 'DATA_SOURCE' },
  { label: 'Images', icon: Image, accept: '.png,.jpg,.jpeg,.webp', defaultIntent: 'BACKGROUND_CONTEXT' },
  { label: 'Other', icon: Paperclip, accept: '*', defaultIntent: 'BACKGROUND_CONTEXT' },
];

async function fileToBase64(file: File): Promise<string> {
  return new Promise((res, rej) => {
    const reader = new FileReader();
    reader.onload = () => res((reader.result as string).split(',')[1]);
    reader.onerror = rej;
    reader.readAsDataURL(file);
  });
}

export function NewSessionForm() {
  const router = useRouter();
  const [query, setQuery] = useState('');
  const [files, setFiles] = useState<FileRow[]>([]);
  const [showConfirm, setShowConfirm] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [pendingAccept, setPendingAccept] = useState<string>('*');
  const [pendingIntent, setPendingIntent] = useState<string>('BACKGROUND_CONTEXT');

  const [fileError, setFileError] = useState<string | null>(null);

  const createMut = useMutation({
    mutationFn: async () => {
      const uploads: FileUpload[] = await Promise.all(
        files.map(async (f) => ({
          filename: f.file.name,
          content_base64: await fileToBase64(f.file),
          intent: f.intent,
          comment: f.comment || undefined,
        })),
      );
      const { session_id } = await api.createSession({ query, files: uploads });
      await api.runSession(session_id);
      return session_id;
    },
    onSuccess: (id) => router.push(`/sessions/${id}`),
  });

  const handleSubmit = () => {
    if (!query.trim()) return;
    if (files.length === 0) { setShowConfirm(true); return; }
    createMut.mutate();
  };

  const handleFileSelected = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = Array.from(e.target.files ?? []);
    setFileError(null);

    if (pendingAccept !== '*') {
      const accepted = new Set(
        pendingAccept.split(',').map((s) => s.trim().toLowerCase()),
      );
      const rejected = selected.filter((f) => {
        const ext = '.' + (f.name.split('.').pop() ?? '').toLowerCase();
        return !accepted.has(ext);
      });
      if (rejected.length > 0) {
        setFileError(`Unsupported format: ${rejected.map((f) => f.name).join(', ')}`);
        e.target.value = '';
        return;
      }
    }

    setFiles((prev) => [
      ...prev,
      ...selected.map((f) => ({ file: f, intent: pendingIntent, comment: '' })),
    ]);
    e.target.value = '';
  };

  const openPicker = (accept: string, defaultIntent: string) => {
    setPendingAccept(accept);
    setPendingIntent(defaultIntent);
    setTimeout(() => fileInputRef.current?.click(), 0);
  };

  return (
    <div className="flex flex-col items-center justify-center min-h-full px-6 py-12">
      <div className="w-full max-w-2xl space-y-6">
        {/* Welcome */}
        <div className="text-center space-y-2">
          <h1 className="text-2xl font-bold text-gray-900">Research Engine</h1>
          <p className="text-sm text-gray-500 max-w-lg mx-auto">
            Ask anything — report topics, market analysis, technical research. Any question gets a systematic, structured analysis.
          </p>
        </div>

        {/* File section */}
        <div className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm space-y-3">
          <p className="text-xs font-semibold text-gray-600 uppercase tracking-wide">Add Files</p>
          <div className="flex gap-2 flex-wrap">
            {FILE_BUTTONS.map(({ label, icon: Icon, accept, defaultIntent }) => (
              <button
                key={label}
                onClick={() => openPicker(accept, defaultIntent)}
                className="flex items-center gap-1.5 rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-600 hover:border-brand-400 hover:text-brand-600 transition-colors"
              >
                <Icon size={14} />
                {label}
              </button>
            ))}
          </div>
          <input
            ref={fileInputRef}
            type="file"
            accept={pendingAccept}
            multiple
            className="hidden"
            onChange={handleFileSelected}
          />

          {fileError && (
            <p className="flex items-center gap-1 text-xs text-red-600">
              <AlertCircle size={12} /> {fileError}
            </p>
          )}

          {/* File list */}
          {files.length > 0 && (
            <div className="space-y-2">
              {files.map((row, i) => (
                <div key={i} className="rounded-lg border border-gray-100 bg-gray-50 p-3 space-y-2">
                  <div className="flex items-center gap-2">
                    <FileText size={13} className="text-gray-400 shrink-0" />
                    <span className="flex-1 text-sm text-gray-700 truncate">{row.file.name}</span>
                    <IntentSelect
                      value={row.intent}
                      onChange={(v) => setFiles((prev) => prev.map((f, j) => j === i ? { ...f, intent: v } : f))}
                    />
                    <button onClick={() => setFiles((prev) => prev.filter((_, j) => j !== i))} className="text-gray-400 hover:text-red-500 transition-colors">
                      <X size={14} />
                    </button>
                  </div>
                  <input
                    type="text"
                    placeholder="Comment (optional)"
                    value={row.comment}
                    onChange={(e) => setFiles((prev) => prev.map((f, j) => j === i ? { ...f, comment: e.target.value } : f))}
                    className="input-base text-xs"
                  />
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Query + Send */}
        <div className="flex gap-2">
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSubmit(); } }}
            placeholder="Enter an analysis topic or question..."
            className="input-base flex-1 resize-none h-12 py-3"
            rows={1}
          />
          <button
            onClick={handleSubmit}
            disabled={!query.trim() || createMut.isPending}
            className="btn-primary flex items-center gap-2 px-5"
          >
            {createMut.isPending ? (
              <span className="animate-spin">⟳</span>
            ) : (
              <Send size={16} />
            )}
          </button>
        </div>

        {createMut.isError && (
          <p className="text-sm text-red-600 flex items-center gap-1">
            <AlertCircle size={14} /> {(createMut.error as Error).message}
          </p>
        )}
      </div>

      {/* Confirm dialog */}
      {showConfirm && (
        <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
          <div className="bg-white rounded-xl shadow-xl p-6 max-w-sm w-full mx-4 space-y-4">
            <h3 className="font-semibold text-gray-900">Proceed without files?</h3>
            <p className="text-sm text-gray-600">
              No files attached. Analysis will proceed using only the text you entered.
              Adding reference materials may improve result accuracy.
            </p>
            <div className="flex justify-end gap-2">
              <button onClick={() => setShowConfirm(false)} className="btn-secondary">Cancel</button>
              <button
                onClick={() => { setShowConfirm(false); createMut.mutate(); }}
                className="btn-primary"
                disabled={createMut.isPending}
              >
                Proceed without files
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function IntentSelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div className="relative">
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="appearance-none rounded border border-gray-200 bg-white pl-2 pr-6 py-1 text-xs text-gray-700 focus:outline-none focus:border-brand-400"
      >
        {INTENT_OPTIONS.map((o) => (
          <option key={o.value} value={o.value}>{o.label}</option>
        ))}
      </select>
      <ChevronDown size={11} className="pointer-events-none absolute right-1.5 top-1/2 -translate-y-1/2 text-gray-400" />
    </div>
  );
}
