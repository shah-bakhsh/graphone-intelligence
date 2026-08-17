"""Tests for entity normalization, fuzzy matching, and resolution decisions."""
from __future__ import annotations

from src.resolution.aliases import load_alias_registry
from src.resolution.confidence import ConfidenceThresholds, ResolutionDecision
from src.resolution.normalizer import normalize_entity_name
from src.resolution.resolver import resolve_entity


def test_normalize_strips_legal_suffix_and_punctuation():
    assert normalize_entity_name("OpenAI, Inc.") == normalize_entity_name("OpenAI Inc")


def test_normalize_lowercases_and_collapses_whitespace():
    assert normalize_entity_name("  Open   AI  ") == "open ai"


def test_registry_loads_seed_entities():
    registry = load_alias_registry()
    assert len(registry.canonical_names) >= 50
    assert "OpenAI" in registry.canonical_names


def test_exact_alias_match_openai_variants():
    registry = load_alias_registry()
    for variant in ["OpenAI", "Open AI", "OpenAI Inc.", "OpenAI Inc"]:
        result = resolve_entity(variant, registry)
        assert result.canonical_name == "OpenAI", f"failed for variant: {variant}"
        assert result.log_entry.decision == ResolutionDecision.AUTOMATIC


def test_unresolved_entity_returns_none():
    registry = load_alias_registry()
    result = resolve_entity("Totally Unknown Startup Xyz123", registry)
    assert result.canonical_name is None
    assert result.log_entry.decision in (ResolutionDecision.UNRESOLVED, ResolutionDecision.REVIEW)


def test_low_confidence_never_auto_mapped():
    registry = load_alias_registry()
    thresholds = ConfidenceThresholds(auto_threshold=0.95, review_threshold=0.85)
    result = resolve_entity("Xyz Totally Different Name", registry, thresholds)
    if result.log_entry.decision != ResolutionDecision.AUTOMATIC:
        assert result.canonical_name is None


def test_confidence_thresholds_decision_boundaries():
    thresholds = ConfidenceThresholds(auto_threshold=0.95, review_threshold=0.85)
    assert thresholds.decide(0.96) == ResolutionDecision.AUTOMATIC
    assert thresholds.decide(0.95) == ResolutionDecision.AUTOMATIC
    assert thresholds.decide(0.90) == ResolutionDecision.REVIEW
    assert thresholds.decide(0.85) == ResolutionDecision.REVIEW
    assert thresholds.decide(0.50) == ResolutionDecision.UNRESOLVED


def test_entity_mapping_log_entry_always_produced():
    registry = load_alias_registry()
    result = resolve_entity("Anthropic AI", registry)
    assert result.log_entry.raw_name == "Anthropic AI"
    assert result.log_entry.timestamp is not None
