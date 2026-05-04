import { useRouter } from 'next/router';
import Head from 'next/head';
import { AppShell } from '@/components/layout/AppShell';
import { ReportView } from '@/components/session/ReportView';

export default function ReportPage() {
  const { query } = useRouter();
  const sessionId = query.id as string | undefined;

  if (!sessionId) return null;

  return (
    <>
      <Head><title>Report — Research Engine</title></Head>
      <AppShell sessionId={sessionId}>
        <ReportView sessionId={sessionId} />
      </AppShell>
    </>
  );
}
