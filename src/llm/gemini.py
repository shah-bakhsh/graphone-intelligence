"""Gemini Flash provider adapter (primary in the fallback chain)."""
from __future__ import annotations

import httpx

from src.llm.base import LLMPayloadTooLargeError, LLMProvider, LLMProviderError, LLMRateLimitError, LLMResponse
from src.llm.chunker import estimate_tokens

GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str | None, model: str = "gemini-1.5-flash", timeout: int = 30):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    async def extract(self, prompt: str, source_text: str) -> LLMResponse:
        if not self.api_key:
            raise LLMProviderError("GEMINI_API_KEY not configured")

        full_prompt = f"{prompt}"
        url = GEMINI_API_URL.format(model=self.model)
        body = {
            "contents": [{"parts": [{"text": full_prompt}]}],
            "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, params={"key": self.api_key}, json=body)

        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After")
            raise LLMRateLimitError("Gemini rate limited", retry_after=float(retry_after) if retry_after else None)
        if resp.status_code == 413:
            raise LLMPayloadTooLargeError("Gemini payload too large")
        if resp.status_code >= 400:
            raise LLMProviderError(f"Gemini error {resp.status_code}: {resp.text[:200]}")

        data = resp.json()
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as exc:
            raise LLMProviderError(f"Unexpected Gemini response shape: {exc}") from exc

        return LLMResponse(
            raw_text=text, provider=self.name, model=self.model,
            input_tokens_estimate=estimate_tokens(full_prompt),
        )
