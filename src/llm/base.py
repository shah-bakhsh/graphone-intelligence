"""Provider-independent LLM interface for structured extraction."""
from __future__ import annotations

import abc
from dataclasses import dataclass
from typing import Optional


class LLMRateLimitError(Exception):
    """Raised for HTTP 429 / provider-reported rate limit responses."""

    def __init__(self, message: str, retry_after: Optional[float] = None):
        self.retry_after = retry_after
        super().__init__(message)


class LLMPayloadTooLargeError(Exception):
    """Raised for HTTP 413 / provider-reported payload-too-large responses."""


class LLMProviderError(Exception):
    """Generic non-retryable provider failure."""


@dataclass
class LLMResponse:
    raw_text: str
    provider: str
    model: str
    input_tokens_estimate: int


class LLMProvider(abc.ABC):
    """Common interface every provider adapter (Gemini/Groq/DeepSeek) implements."""

    name: str = "unspecified"
    model: str = "unspecified"

    @abc.abstractmethod
    async def extract(self, prompt: str, source_text: str) -> LLMResponse:
        """Send a structured-extraction request and return the raw text
        response. Must raise LLMRateLimitError / LLMPayloadTooLargeError /
        LLMProviderError as appropriate rather than swallowing errors, so
        the orchestrator can apply the correct policy for each failure mode.
        """
        raise NotImplementedError
