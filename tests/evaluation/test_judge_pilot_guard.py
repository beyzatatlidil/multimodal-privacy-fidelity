"""Offline tests for judge pilot safeguards."""

from copy import deepcopy
from decimal import Decimal

import pytest

from evaluation.judge_input import canonical_json, sha256_text
from evaluation.judge_pilot_guard import (
    validate_pilot,
    validate_approval,
)


@pytest.fixture
def pilot():
    requests = []

    for i in range(5):
        eid = f"EV-TEST-{i}"

        request = {
            "model": "google/gemini-2.5-flash-lite",
            "temperature": 0,
            "max_tokens": 8192,
            "reasoning": {"enabled": False},
            "provider": {
                "order": ["google-ai-studio"],
                "allow_fallbacks": False,
                "require_parameters": True,
            },
            "response_format": {
                "type": "json_schema",
                "json_schema": {"strict": True},
            },
        }

        requests.append({
            "evaluation_id": eid,
            "candidate": {
                "request": request,
                "request_sha256": sha256_text(
                    canonical_json(request)
                ),
                "provenance": {"evaluation_id": eid},
                "approved_for_execution": False,
            },
        })

    return {
        "status": "structured_offline_candidates",
        "record_count": 5,
        "approved_for_execution": False,
        "eligible_for_final_analysis": False,
        "requests": requests,
    }


@pytest.fixture
def approval(pilot):
    return {
        "pilot_sha256": validate_pilot(pilot),
        "researcher_a_approved": True,
        "researcher_b_approved": True,
        "protocol_approved": True,
        "budget_approved": True,
        "approved_for_execution": True,
        "max_cost_usd": "0.10",
    }


def test_valid_pilot(pilot):
    assert validate_pilot(pilot) == sha256_text(
        canonical_json(pilot)
    )


def test_valid_approval(pilot, approval):
    assert validate_approval(approval, pilot) == Decimal("0.10")


def test_tampered_request(pilot):
    pilot["requests"][0]["candidate"]["request"]["max_tokens"] = 100

    with pytest.raises(ValueError):
        validate_pilot(pilot)


def test_duplicate_record(pilot):
    pilot["requests"][1] = deepcopy(pilot["requests"][0])

    with pytest.raises(ValueError):
        validate_pilot(pilot)


def test_wrong_record_count(pilot):
    pilot["requests"].pop()

    with pytest.raises(ValueError):
        validate_pilot(pilot)


def test_final_analysis_prohibited(pilot):
    pilot["eligible_for_final_analysis"] = True

    with pytest.raises(ValueError):
        validate_pilot(pilot)


@pytest.mark.parametrize("field", [
    "researcher_a_approved",
    "researcher_b_approved",
    "protocol_approved",
    "budget_approved",
    "approved_for_execution",
])
def test_missing_approval(pilot, approval, field):
    approval[field] = False

    with pytest.raises(PermissionError):
        validate_approval(approval, pilot)


@pytest.mark.parametrize("budget", [
    "0", "-1", "NaN", "Infinity", "invalid"
])
def test_invalid_budget(pilot, approval, budget):
    approval["max_cost_usd"] = budget

    with pytest.raises(ValueError):
        validate_approval(approval, pilot)


def test_wrong_pilot_hash(pilot, approval):
    approval["pilot_sha256"] = "invalid"

    with pytest.raises(ValueError):
        validate_approval(approval, pilot)


def test_provider_fallback_rejected(pilot):
    candidate = pilot["requests"][0]["candidate"]
    request = candidate["request"]

    request["provider"]["allow_fallbacks"] = True
    candidate["request_sha256"] = sha256_text(
        canonical_json(request)
    )

    with pytest.raises(ValueError):
        validate_pilot(pilot)
