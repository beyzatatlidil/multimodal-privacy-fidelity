"""Tests for judge structured output configuration."""

from copy import deepcopy

import pytest

from evaluation.judge_parser import load_schema
from evaluation.judge_input import canonical_json, sha256_text
from evaluation.judge_structured_output import (
    build_response_format,
    add_structured_output,
)


@pytest.fixture
def candidate():
    request = {
        "model": "google/gemini-2.5-flash-lite",
        "messages": [],
        "temperature": 0.0,
        "max_tokens": 8192,
        "provider": {
            "order": ["google-ai-studio"],
            "allow_fallbacks": False,
        },
    }

    return {
        "request": request,
        "request_sha256": sha256_text(canonical_json(request)),
        "status": "offline_candidate",
        "approved_for_execution": False,
    }


def test_response_format():
    result = build_response_format()

    assert result["type"] == "json_schema"
    assert result["json_schema"]["strict"] is True


def test_original_schema_unchanged():
    original = deepcopy(load_schema())

    build_response_format()

    assert load_schema() == original


def test_schema_version_conversion():
    schema = build_response_format()["json_schema"]["schema"]

    assert schema["properties"]["schema_version"] == {
        "type": "string",
        "enum": ["0.1.0"],
    }


def test_schema_definitions_preserved():
    schema = build_response_format()["json_schema"]["schema"]

    assert schema["$defs"] == load_schema()["$defs"]


def test_candidate_not_mutated(candidate):
    original = deepcopy(candidate)

    add_structured_output(candidate)

    assert candidate == original


def test_provider_constraints(candidate):
    result = add_structured_output(candidate)

    provider = result["request"]["provider"]

    assert provider["allow_fallbacks"] is False
    assert provider["require_parameters"] is True


def test_request_hash_updated(candidate):
    result = add_structured_output(candidate)

    assert result["request_sha256"] == sha256_text(
        canonical_json(result["request"])
    )

    assert result["parent_request_sha256"] == (
        candidate["request_sha256"]
    )

    assert result["request_sha256"] != (
        candidate["request_sha256"]
    )


def test_execution_remains_locked(candidate):
    result = add_structured_output(candidate)

    assert result["approved_for_execution"] is False


def test_tampered_request_rejected(candidate):
    candidate["request"]["max_tokens"] = 100

    with pytest.raises(ValueError):
        add_structured_output(candidate)


def test_approved_candidate_rejected(candidate):
    candidate["approved_for_execution"] = True

    with pytest.raises(ValueError):
        add_structured_output(candidate)


def test_duplicate_configuration_rejected(candidate):
    result = add_structured_output(candidate)

    with pytest.raises(ValueError):
        add_structured_output(result)


def test_provider_fallback_rejected(candidate):
    candidate["request"]["provider"]["allow_fallbacks"] = True

    candidate["request_sha256"] = sha256_text(
        canonical_json(candidate["request"])
    )

    with pytest.raises(ValueError):
        add_structured_output(candidate)
