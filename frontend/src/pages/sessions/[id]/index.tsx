import { useRouter } from 'next/router';
import Head from 'next/head';
import { AppShell } from '@/components/layout/AppShell';
import { SessionView } from '@/components/session/SessionView';

export default function SessionPage() {
  const { query } = useRouter();
  const sessionId = query.id as string | undefined;

  if (!sessionId) return null;

  return (
    <>
      <Head><title>Session — Research Engine</title></Head>
      <AppShell sessionId={sessionId}>
        <SessionView sessionId={sessionId} />
      </AppShell>
    </>
  );
}
