"""LLM output hallucination defense: schema validation + provenance checks.

Implements the reject list from spec section 18. Nothing here corrects or
"fixes up" LLM output - a failing record is rejected and logged, never
silently patched, since silent patching is itself a form of fabrication.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any, Type

from pydantic import BaseModel, ValidationError

logger = logging.getLogger("graphone.llm.validator")


@dataclass
class ValidationOutcome:
    valid: bool
    parsed: dict[str, Any] | None
    errors: list[str]


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines)
    return text.strip()


def parse_llm_json(raw_text: str) -> tuple[dict[str, Any] | None, str | None]:
    """Parse raw LLM text as JSON, tolerating accidental code fences.

    Returns (parsed_dict, error_message). error_message is None on success.
    """
    cleaned = _strip_code_fences(raw_text)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        return None, f"invalid_json: {exc}"
    if not isinstance(data, dict):
        return None, "not_a_json_object"
    return data, None


def validate_against_schema(data: dict[str, Any], model_cls: Type[BaseModel]) -> ValidationOutcome:
    """Validate a parsed dict against a Pydantic content model.

    Rejects on: invalid types, invalid enum values, malformed dates/URLs -
    all enforced by the Pydantic field validators defined in src/schemas/*.
    """
    try:
        instance = model_cls.model_validate(data)
        return ValidationOutcome(valid=True, parsed=instance.model_dump(mode="json"), errors=[])
    except ValidationError as exc:
        errors = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return ValidationOutcome(valid=False, parsed=None, errors=errors)


def check_provenance(record: dict[str, Any], source_text: str, key_fields: list[str]) -> list[str]:
    """Best-effort traceability check: flag fields whose string value does
    not appear anywhere in the source text, as a signal of possible
    unsupported/hallucinated content. This is a heuristic safeguard, not a
    proof - it never blocks fields that are legitimately null.
    """
    warnings: list[str] = []
    lowered_source = (source_text or "").lower()
    for field in key_fields:
        value = record.get(field)
        if isinstance(value, str) and value and value.lower() not in lowered_source:
            warnings.append(f"field '{field}' value not found verbatim in source text (possible unsupported claim)")
    return warnings
