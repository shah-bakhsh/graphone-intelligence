"""Strict extraction prompt templates enforcing the anti-hallucination rule."""
from __future__ import annotations

SYSTEM_INSTRUCTIONS = """You are an information extraction engine.

Use ONLY information contained in the supplied source text.
Never infer missing facts.
Never use outside knowledge.
If a field is absent from the source text, return null for that field.
Every extracted fact must be traceable to the source text.
Return valid JSON only - no markdown fences, no commentary, no preamble.
"""


def build_extraction_prompt(record_type: str, json_schema: dict, source_text: str) -> str:
    """Build a strict extraction prompt for a given record type and schema.

    `json_schema` should be a plain dict (e.g. via Pydantic's
    `model_json_schema()`) describing the exact fields to fill in.
    """
    import json as _json

    schema_str = _json.dumps(json_schema, indent=2)
    return (
        f"{SYSTEM_INSTRUCTIONS}\n"
        f"Record type: {record_type}\n\n"
        f"Target JSON schema:\n{schema_str}\n\n"
        f"Source text:\n\"\"\"\n{source_text}\n\"\"\"\n\n"
        f"Return a single JSON object matching the schema above, using only "
        f"facts present in the source text. Use null for any field not "
        f"explicitly present in the source text."
    )
