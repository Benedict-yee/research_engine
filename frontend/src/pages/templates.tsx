import Head from 'next/head';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Trash2, Copy } from 'lucide-react';
import { useRouter } from 'next/router';
import { AppShell } from '@/components/layout/AppShell';
import { api } from '@/lib/api';

export default function TemplatesPage() {
  const router = useRouter();
  const qc = useQueryClient();

  const { data: templates = [], isLoading } = useQuery({
    queryKey: ['templates'],
    queryFn: api.listTemplates,
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => api.deleteTemplate(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['templates'] }),
  });

  return (
    <>
      <Head><title>Templates — Research Engine</title></Head>
      <AppShell>
        <div className="p-6 max-w-3xl mx-auto">
          <h1 className="text-xl font-bold text-gray-900 mb-6">Session Templates</h1>

          {isLoading && <p className="text-sm text-gray-400">Loading...</p>}
          {!isLoading && templates.length === 0 && (
            <div className="rounded-xl border border-dashed border-gray-300 p-10 text-center">
              <p className="text-sm text-gray-400">No saved templates.</p>
              <p className="text-xs text-gray-300 mt-1">You can save a template after a session completes.</p>
            </div>
          )}

          <div className="space-y-3">
            {templates.map((t) => (
              <div key={t.id} className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm flex items-start gap-4">
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-gray-800">{t.name}</p>
                  {t.description && <p className="text-xs text-gray-500 mt-0.5">{t.description}</p>}
                  <p className="text-xs text-gray-400 mt-1">{new Date(t.created_at).toLocaleString()}</p>
                </div>
                <div className="flex gap-2 shrink-0">
                  <button
                    onClick={() => router.push(`/?template_id=${t.id}`)}
                    className="flex items-center gap-1.5 btn-secondary text-xs py-1.5"
                  >
                    <Copy size={12} /> Use
                  </button>
                  <button
                    onClick={() => { if (confirm('Delete this template?')) deleteMut.mutate(t.id); }}
                    className="flex items-center gap-1.5 rounded border border-red-200 px-2 py-1.5 text-xs text-red-600 hover:bg-red-50 transition-colors"
                  >
                    <Trash2 size={12} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </AppShell>
    </>
  );
}
