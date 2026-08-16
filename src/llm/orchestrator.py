"""LLM orchestrator: primary -> retry -> fallback -> retry -> fallback.

Ties together: provider chain (gemini -> groq -> deepseek), 429 handling
with backoff/jitter + provider-health cooldown, 413 handling via semantic
chunking + merge, strict prompts, and schema validation / hallucination
rejection. This is the only entry point pipelines should use for
LLM-backed structuring.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Type

from pydantic import BaseModel

from src.llm.base import LLMPayloadTooLargeError, LLMProvider, LLMProviderError, LLMRateLimitError
from src.llm.chunker import Chunk, prepare_content_for_llm
from src.llm.prompts import build_extraction_prompt
from src.llm.retry import ProviderHealthTracker
from src.llm.validator import check_provenance, parse_llm_json, validate_against_schema
from src.utils.retry import RetryExhaustedError, RetryPolicy, retry_async

logger = logging.getLogger("graphone.llm.orchestrator")


@dataclass
class ExtractionResult:
    success: bool
    data: dict[str, Any] | None
    provider_used: str | None
    attempts: int
    errors: list[str]
    provenance_warnings: list[str]


class LLMOrchestrator:
    def __init__(
        self,
        providers: list[LLMProvider],
        max_input_tokens: int = 6000,
        chunk_size_chars: int = 4000,
        chunk_overlap_chars: int = 200,
        retry_policy: RetryPolicy | None = None,
        health_tracker: ProviderHealthTracker | None = None,
    ):
        self.providers = providers
        self.max_input_tokens = max_input_tokens
        self.chunk_size_chars = chunk_size_chars
        self.chunk_overlap_chars = chunk_overlap_chars
        self.retry_policy = retry_policy or RetryPolicy(max_attempts=3)
        self.health = health_tracker or ProviderHealthTracker()
        self.metrics = {
            "llm_calls": 0, "llm_failures": 0, "rate_limit_429": 0,
            "payload_too_large_413": 0, "provider_fallback_count": 0,
        }

    async def _call_provider_with_retry(self, provider: LLMProvider, prompt: str, chunk_text: str):
        async def _do_call():
            self.metrics["llm_calls"] += 1
            return await provider.extract(prompt, chunk_text)

        def _is_retryable(exc: Exception) -> bool:
            return isinstance(exc, LLMRateLimitError)

        def _retry_after(exc: Exception):
            if isinstance(exc, LLMRateLimitError):
                self.metrics["rate_limit_429"] += 1
                self.health.report_rate_limited(provider.name)
                return exc.retry_after
            return None

        try:
            response = await retry_async(
                _do_call, self.retry_policy, is_retryable=_is_retryable, get_retry_after=_retry_after,
            )
            self.health.report_success(provider.name)
            return response
        except RetryExhaustedError as exc:
            # retry_async wraps the original error; unwrap it so callers can
            # pattern-match on LLMRateLimitError / LLMPayloadTooLargeError /
            # LLMProviderError as documented in src.llm.base.
            original = exc.last_error
            if isinstance(original, LLMPayloadTooLargeError):
                self.metrics["payload_too_large_413"] += 1
            if original is not None:
                raise original from exc
            raise

    async def _extract_chunk(self, chunk: Chunk, record_type: str, model_cls: Type[BaseModel]) -> ExtractionResult:
        schema = model_cls.model_json_schema()
        prompt = build_extraction_prompt(record_type, schema, chunk.text)

        available_providers = [p for p in self.providers if self.health.is_available(p.name)] or self.providers
        errors: list[str] = []

        for idx, provider in enumerate(available_providers):
            if idx > 0:
                self.metrics["provider_fallback_count"] += 1
            try:
                response = await self._call_provider_with_retry(provider, prompt, chunk.text)
            except LLMPayloadTooLargeError:
                errors.append(f"{provider.name}: payload_too_large")
                continue  # a smaller chunk might still succeed on this provider
            except (LLMRateLimitError, LLMProviderError) as exc:
                self.metrics["llm_failures"] += 1
                errors.append(f"{provider.name}: {exc}")
                continue

            parsed, parse_error = parse_llm_json(response.raw_text)
            if parse_error:
                errors.append(f"{provider.name}: {parse_error}")
                continue

            outcome = validate_against_schema(parsed, model_cls)
            if not outcome.valid:
                errors.append(f"{provider.name}: schema_validation_failed: {'; '.join(outcome.errors)}")
                continue

            warnings = check_provenance(parsed, chunk.text, key_fields=["title", "entityName", "company", "role"])
            return ExtractionResult(
                success=True, data=outcome.parsed, provider_used=provider.name,
                attempts=idx + 1, errors=errors, provenance_warnings=warnings,
            )

        return ExtractionResult(success=False, data=None, provider_used=None,
                                 attempts=len(available_providers), errors=errors, provenance_warnings=[])

    async def extract(
        self,
        record_type: str,
        model_cls: Type[BaseModel],
        html: str | None = None,
        raw_text: str | None = None,
    ) -> ExtractionResult:
        """Run the full 413-safe, 429-safe, schema-validated extraction
        pipeline for one document and return a single merged result.

        When content must be chunked, per-chunk results are merged field by
        field: the first chunk to successfully populate a given non-null
        field wins (priority chunk - title/date - is processed first).
        """
        chunks = prepare_content_for_llm(
            html, raw_text, self.max_input_tokens, self.chunk_size_chars, self.chunk_overlap_chars,
        )
        if not chunks:
            return ExtractionResult(False, None, None, 0, ["no_content_to_extract"], [])

        if len(chunks) == 1:
            return await self._extract_chunk(chunks[0], record_type, model_cls)

        merged: dict[str, Any] = {}
        all_errors: list[str] = []
        all_warnings: list[str] = []
        provider_used = None
        total_attempts = 0
        any_success = False

        for chunk in sorted(chunks, key=lambda c: not c.is_priority):
            result = await self._extract_chunk(chunk, record_type, model_cls)
            total_attempts += result.attempts
            all_errors.extend(result.errors)
            all_warnings.extend(result.provenance_warnings)
            if result.success and result.data:
                any_success = True
                provider_used = provider_used or result.provider_used
                for key, value in result.data.items():
                    if merged.get(key) in (None, "", []) and value not in (None, "", []):
                        merged[key] = value

        if not any_success:
            return ExtractionResult(False, None, None, total_attempts, all_errors, all_warnings)

        # Re-validate the merged record end-to-end.
        outcome = validate_against_schema(merged, model_cls)
        if not outcome.valid:
            all_errors.append(f"merged_schema_validation_failed: {'; '.join(outcome.errors)}")
            return ExtractionResult(False, None, provider_used, total_attempts, all_errors, all_warnings)

        return ExtractionResult(True, outcome.parsed, provider_used, total_attempts, all_errors, all_warnings)
