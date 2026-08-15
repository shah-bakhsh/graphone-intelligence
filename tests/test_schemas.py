"""Tests for Pydantic schema validation - the anti-hallucination enforcement layer."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.llm.validator import parse_llm_json, validate_against_schema
from src.schemas.common import SourceRef
from src.schemas.job import JobContent
from src.schemas.product import ProductContent, PricingModel
from src.schemas.research import ResearchContent
from src.schemas.startup import StartupContent


def test_source_ref_rejects_non_http_url():
    with pytest.raises(ValidationError):
        SourceRef(name="test", url="not-a-url")


def test_source_ref_accepts_valid_url():
    ref = SourceRef(name="test", url="https://example.com/page")
    assert ref.url == "https://example.com/page"


def test_startup_content_requires_entity_name():
    with pytest.raises(ValidationError):
        StartupContent(entityName="")


def test_product_pricing_model_rejects_invalid_enum():
    with pytest.raises(ValidationError):
        ProductContent(startupName="TestCo", pricingModel="SUBSCRIPTION")  # not a valid enum


def test_product_pricing_model_accepts_null():
    content = ProductContent(startupName="TestCo", pricingModel=None)
    assert content.pricingModel is None


def test_product_pricing_model_accepts_valid_enum():
    content = ProductContent(startupName="TestCo", pricingModel=PricingModel.FREEMIUM)
    assert content.pricingModel == PricingModel.FREEMIUM


def test_research_content_rejects_invalid_paper_url():
    with pytest.raises(ValidationError):
        ResearchContent(title="Test Paper", paper_url="ftp://not-http.com/paper")


def test_research_content_rejects_non_github_url():
    with pytest.raises(ValidationError):
        ResearchContent(title="Test Paper", paper_url="https://arxiv.org/abs/1234", github_url="https://gitlab.com/x/y")


def test_research_content_allows_null_github_fields():
    content = ResearchContent(title="Test Paper", paper_url="https://arxiv.org/abs/1234")
    assert content.github_url is None
    assert content.github_stars is None


def test_job_content_rejects_missing_role():
    with pytest.raises(ValidationError):
        JobContent(company="TestCo", role="", url="https://example.com/job")


def test_parse_llm_json_strips_code_fences():
    text = '```json\n{"a": 1}\n```'
    parsed, err = parse_llm_json(text)
    assert err is None
    assert parsed == {"a": 1}


def test_parse_llm_json_rejects_malformed_json():
    parsed, err = parse_llm_json("{not valid json,,,")
    assert parsed is None
    assert err is not None


def test_parse_llm_json_rejects_non_object():
    parsed, err = parse_llm_json("[1, 2, 3]")
    assert parsed is None
    assert err == "not_a_json_object"


def test_validate_against_schema_rejects_invalid_type():
    data = {"startupName": "TestCo", "pricingModel": "NOT_A_REAL_MODEL"}
    outcome = validate_against_schema(data, ProductContent)
    assert outcome.valid is False
    assert len(outcome.errors) > 0


def test_validate_against_schema_accepts_valid_data():
    data = {"startupName": "TestCo", "canonicalStartupName": None, "productName": None,
             "pricingModel": "FREE", "tagline": None, "url": None}
    outcome = validate_against_schema(data, ProductContent)
    assert outcome.valid is True
    assert outcome.parsed["pricingModel"] == "FREE"


def test_extra_fields_rejected_by_strict_schema():
    """Anti-hallucination: schemas use extra='forbid' so an LLM cannot smuggle
    in unexpected fields that weren't part of the contract."""
    data = {"startupName": "TestCo", "fabricatedField": "should not be allowed"}
    outcome = validate_against_schema(data, ProductContent)
    assert outcome.valid is False
