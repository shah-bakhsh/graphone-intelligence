"""Groq (Llama) provider adapter (secondary fallback)."""
from __future__ import annotations

import httpx

from src.llm.base import LLMPayloadTooLargeError, LLMProvider, LLMProviderError, LLMRateLimitError, LLMResponse
from src.llm.chunker import estimate_tokens

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqProvider(LLMProvider):
    name = "groq"

    def __init__(self, api_key: str | None, model: str = "llama-3.3-70b-versatile", timeout: int = 30):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    async def extract(self, prompt: str, source_text: str) -> LLMResponse:
        if not self.api_key:
            raise LLMProviderError("GROQ_API_KEY not configured")

        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(GROQ_API_URL, headers=headers, json=body)

        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After")
            raise LLMRateLimitError("Groq rate limited", retry_after=float(retry_after) if retry_after else None)
        if resp.status_code == 413:
            raise LLMPayloadTooLargeError("Groq payload too large")
        if resp.status_code >= 400:
            raise LLMProviderError(f"Groq error {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise LLMProviderError(f"Unexpected Groq response shape: {exc}") from exc

        return LLMResponse(
            raw_text=text, provider=self.name, model=self.model,
            input_tokens_estimate=estimate_tokens(prompt),
        )
