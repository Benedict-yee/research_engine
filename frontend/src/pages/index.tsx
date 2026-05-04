import Head from 'next/head';
import { AppShell } from '@/components/layout/AppShell';
import { NewSessionForm } from '@/components/session/NewSessionForm';

export default function HomePage() {
  return (
    <>
      <Head><title>Research Engine</title></Head>
      <AppShell>
        <NewSessionForm />
      </AppShell>
    </>
  );
}
