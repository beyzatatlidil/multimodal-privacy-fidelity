"""Tests for offline judge pilot cost estimation."""

from decimal import Decimal
from copy import deepcopy

import pytest

from evaluation.judge_pilot_budget import (
    estimate_request_cost,
    estimate_pilot_cost,
    check_remaining_budget,
)


@pytest.fixture
def request_data():
    return {
        "messages": [
            {"role": "system", "content": "A" * 20000},
            {"role": "user", "content": "B" * 2000},
        ],
        "max_tokens": 8192,
    }


def test_positive_estimate(request_data):
    assert estimate_request_cost(request_data) > 0


def test_exact_estimate(request_data):
    assert estimate_request_cost(request_data) == Decimal("0.00525216")


def test_schema_cost_included(request_data):
    original = estimate_request_cost(request_data)

    request_data["response_format"] = {
        "type": "json_schema",
        "json_schema": {"strict": True},
    }

    assert estimate_request_cost(request_data) > original


def test_longer_input_increases_cost(request_data):
    longer = deepcopy(request_data)
    longer["messages"][0]["content"] += "A" * 10000

    assert estimate_request_cost(longer) > estimate_request_cost(request_data)


def test_larger_output_increases_cost(request_data):
    larger = deepcopy(request_data)
    larger["max_tokens"] = 16000

    assert estimate_request_cost(larger) > estimate_request_cost(request_data)


def test_pilot_total(request_data):
    pilot = {
        "requests": [
            {"candidate": {"request": request_data}}
            for _ in range(5)
        ]
    }

    assert estimate_pilot_cost(pilot) == (
        estimate_request_cost(request_data) * 5
    )


def test_sufficient_budget(request_data):
    assert check_remaining_budget(
        request_data, "0.00", "0.10"
    ) == estimate_request_cost(request_data)


def test_insufficient_budget(request_data):
    with pytest.raises(PermissionError):
        check_remaining_budget(request_data, "0.00", "0.001")


def test_previous_spending_counted(request_data):
    with pytest.raises(PermissionError):
        check_remaining_budget(request_data, "0.099", "0.10")


@pytest.mark.parametrize("spent", [
    "-1", "NaN", "Infinity"
])
def test_invalid_spending(request_data, spent):
    with pytest.raises(ValueError):
        check_remaining_budget(request_data, spent, "0.10")


@pytest.mark.parametrize("budget", [
    "0", "-1", "NaN", "Infinity"
])
def test_invalid_budget(request_data, budget):
    with pytest.raises(ValueError):
        check_remaining_budget(request_data, "0", budget)
