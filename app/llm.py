import os
import re
from typing import Any

# Anthropic pricing per 1M tokens (input / output)
ANTHROPIC_PRICING: dict[str, tuple[float, float]] = {
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-opus-4-7": (15.0, 75.0),
    "claude-haiku-4-5-20251001": (0.8, 4.0),
}

# OpenAI pricing per 1M tokens (input / output)
OPENAI_PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o": (5.0, 15.0),
    "gpt-4o-mini": (0.15, 0.6),
}


def get_llm_client(node_type: str) -> tuple[Any, str]:
    env_key = node_type.replace("-", "_").upper()
    model = os.getenv(f"MODEL_{env_key}", os.getenv("DEFAULT_MODEL", "claude-sonnet-4-6"))
    provider = os.getenv("LLM_PROVIDER", "anthropic")
    if provider == "openai":
        from openai import AsyncOpenAI
        return AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY")), model
    from anthropic import AsyncAnthropic
    return AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY")), model


def compute_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    provider = os.getenv("LLM_PROVIDER", "anthropic")
    pricing = ANTHROPIC_PRICING if provider == "anthropic" else OPENAI_PRICING
    rates = pricing.get(model, (3.0, 15.0))
    return (input_tokens * rates[0] + output_tokens * rates[1]) / 1_000_000


def _strip_json_fences(text: str) -> str:
    text = text.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    return m.group(1).strip() if m else text


async def call_llm_vision(
    client: Any, model: str, system: str, user: str, image_b64: str, media_type: str
) -> tuple[str, int, int]:
    """Vision call with an image. Returns (text, input_tokens, output_tokens)."""
    provider = os.getenv("LLM_PROVIDER", "anthropic")
    max_tokens = int(os.getenv("LLM_MAX_TOKENS", 8192))
    temperature = float(os.getenv("LLM_TEMPERATURE", 0.3))

    if provider == "openai":
        resp = await client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": [
                    {"type": "image_url", "image_url": {"url": f"data:{media_type};base64,{image_b64}"}},
                    {"type": "text", "text": user},
                ]},
            ],
            max_tokens=max_tokens,
            temperature=temperature,
        )
        text = _strip_json_fences(resp.choices[0].message.content or "")
        return text, resp.usage.prompt_tokens, resp.usage.completion_tokens
    else:
        resp = await client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": image_b64}},
                {"type": "text", "text": user},
            ]}],
        )
        text = _strip_json_fences(resp.content[0].text)
        return text, resp.usage.input_tokens, resp.usage.output_tokens


async def call_llm(client: Any, model: str, system: str, user: str) -> tuple[str, int, int]:
    """Returns (text, input_tokens, output_tokens)."""
    provider = os.getenv("LLM_PROVIDER", "anthropic")
    max_tokens = int(os.getenv("LLM_MAX_TOKENS", 8192))
    temperature = float(os.getenv("LLM_TEMPERATURE", 0.3))

    if provider == "openai":
        resp = await client.chat.completions.create(
            model=model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens=max_tokens,
            temperature=temperature,
        )
        text = _strip_json_fences(resp.choices[0].message.content or "")
        return text, resp.usage.prompt_tokens, resp.usage.completion_tokens
    else:
        resp = await client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        text = _strip_json_fences(resp.content[0].text)
        return text, resp.usage.input_tokens, resp.usage.output_tokens
