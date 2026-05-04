import {
  CopilotRuntime,
  AnthropicAdapter,
  OpenAIAdapter,
  copilotRuntimeNextJSPagesRouterEndpoint,
} from '@copilotkit/runtime';
import { NextApiRequest, NextApiResponse } from 'next';

export const config = {
  api: {
    bodyParser: { sizeLimit: '4mb' },
    responseLimit: false,
  },
};

export default async function copilotKitHandler(
  req: NextApiRequest,
  res: NextApiResponse,
) {
  const provider = process.env.LLM_PROVIDER ?? 'anthropic';

  let serviceAdapter;

  if (provider === 'openai') {
    const OpenAI = (await import('openai')).default;
    serviceAdapter = new OpenAIAdapter({
      openai: new OpenAI({ apiKey: process.env.OPENAI_API_KEY }),
      model: process.env.COPILOT_MODEL ?? 'gpt-4o-mini',
    });
  } else {
    const Anthropic = (await import('@anthropic-ai/sdk')).default;
    serviceAdapter = new AnthropicAdapter({
      anthropic: new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY }),
      model: process.env.COPILOT_MODEL ?? 'claude-haiku-4-5-20251001',
    });
  }

  const handler = copilotRuntimeNextJSPagesRouterEndpoint({
    runtime: new CopilotRuntime(),
    serviceAdapter,
    endpoint: '/api/copilotkit',
  });

  return handler(req as any, res as any);
}
