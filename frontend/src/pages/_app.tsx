import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import dynamic from 'next/dynamic';
import type { AppProps } from 'next/app';
import '@/styles/globals.css';

// CopilotKit uses useLayoutEffect internally — disable SSR to avoid hydration mismatch
const CopilotKit = dynamic(
  () => import('@copilotkit/react-core').then((m) => ({ default: m.CopilotKit })),
  { ssr: false },
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 2000 },
  },
});

export default function App({ Component, pageProps }: AppProps) {
  return (
    <QueryClientProvider client={queryClient}>
      <CopilotKit runtimeUrl="/api/copilotkit">
        <Component {...pageProps} />
      </CopilotKit>
    </QueryClientProvider>
  );
}
