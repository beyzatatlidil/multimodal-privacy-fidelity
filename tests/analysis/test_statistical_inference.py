"""Mathematical reference tests for statistical inference."""

import pytest

from analysis.inference import paired_sign_flip
from analysis.multiplicity import holm_adjust

from analysis.effect_estimation import (
    describe_effect,
    case_bootstrap_ci,
    linear_quantile,
)

from analysis.event_bounds import zero_event_upper_bound


def test_exact_sign_flip_reference():

    result = paired_sign_flip(
        [0.25, 0.5, 0.25, 0.5],
        seed=42,
    )

    assert result["p_value"] == 0.125
    assert result["mean_difference"] == 0.375
    assert result["draws"] == 16
    assert result["extreme_count"] == 2


def test_exact_two_pairs():

    result = paired_sign_flip(
        [0.5, 0.5],
        seed=42,
    )

    assert result["p_value"] == 0.5


def test_zero_observed_difference():

    result = paired_sign_flip(
        [0.5, -0.5],
        seed=42,
    )

    assert result["p_value"] == 1.0


def test_all_zero_differences():

    result = paired_sign_flip(
        [0.0] * 40,
        seed=42,
    )

    assert result["p_value"] == 1.0
    assert result["mean_difference"] == 0.0
    assert result["n_cases"] == 40


def test_zero_differences_retained_in_mean():

    result = paired_sign_flip(
        [0.5, 0.5, 0.0, 0.0],
        seed=42,
    )

    assert result["mean_difference"] == 0.25
    assert result["n_cases"] == 4
    assert result["nonzero_case_count"] == 2


@pytest.mark.parametrize("values", [[], [0.5]])
def test_insufficient_pairs(values):

    result = paired_sign_flip(values, seed=42)

    assert result["p_value"] is None
    assert result["method"] == "insufficient_pairs"


def test_two_sided_sign_invariance():

    first = paired_sign_flip(
        [0.1, 0.2, -0.1, 0.4],
        seed=42,
    )

    second = paired_sign_flip(
        [-0.1, -0.2, 0.1, -0.4],
        seed=42,
    )

    assert first["p_value"] == second["p_value"]


def test_exact_order_invariance():

    values = [0.25, -0.5, 0.75, 0.1]

    first = paired_sign_flip(values, seed=42)

    second = paired_sign_flip(
        list(reversed(values)),
        seed=42,
    )

    assert first["p_value"] == second["p_value"]


def test_monte_carlo_reproducibility():

    values = [0.25] * 20

    arguments = {
        "seed": 42,
        "exact_limit": 8,
        "monte_carlo_draws": 2000,
    }

    first = paired_sign_flip(values, **arguments)

    second = paired_sign_flip(values, **arguments)

    assert first == second

    assert first["method"] == "monte_carlo_sign_flip"

    assert first["p_value"] == (
        first["extreme_count"] + 1
    ) / 2001


def test_monte_carlo_p_never_zero():

    result = paired_sign_flip(
        [0.5] * 40,
        seed=42,
        monte_carlo_draws=1000,
    )

    assert result["p_value"] >= 1 / 1001


@pytest.mark.parametrize(
    "value",
    [float("nan"), float("inf"), -1.1, 1.1],
)
def test_invalid_difference(value):

    with pytest.raises(ValueError):
        paired_sign_flip([value], seed=42)


@pytest.mark.parametrize(
    "value", [None, True, "0.5"]
)
def test_invalid_difference_type(value):

    with pytest.raises(TypeError):
        paired_sign_flip([value], seed=42)


def test_holm_reference():

    result = holm_adjust({
        "a": 0.008,
        "b": 0.021,
        "c": 0.030,
        "d": 0.140,
    })

    adjusted = result["hypotheses"]

    assert adjusted["a"]["adjusted_p_value"] == pytest.approx(0.032)
    assert adjusted["b"]["adjusted_p_value"] == pytest.approx(0.063)
    assert adjusted["c"]["adjusted_p_value"] == pytest.approx(0.063)
    assert adjusted["d"]["adjusted_p_value"] == pytest.approx(0.140)


def test_holm_fixed_family_missing():

    result = holm_adjust({
        "a": 0.02,
        "b": None,
        "c": None,
        "d": None,
    })

    assert result["family_size"] == 4

    assert result["estimable_count"] == 1

    assert result["hypotheses"]["a"][
        "adjusted_p_value"
    ] == pytest.approx(0.08)

    assert result["hypotheses"]["b"][
        "adjusted_p_value"
    ] is None


def test_holm_equal_p_values():

    result = holm_adjust({
        "a": 0.01,
        "b": 0.01,
        "c": 0.01,
        "d": 0.01,
    })

    assert all(
        item["adjusted_p_value"] == pytest.approx(0.04)
        for item in result["hypotheses"].values()
    )


def test_holm_upper_bound():

    result = holm_adjust({
        "a": 0.9,
        "b": 0.95,
    })

    assert all(
        item["adjusted_p_value"] == 1.0
        for item in result["hypotheses"].values()
    )


@pytest.mark.parametrize(
    "value",
    [-0.1, 1.1, True, "0.05", float("nan")],
)
def test_invalid_holm_p(value):

    with pytest.raises(ValueError):
        holm_adjust({"a": value})


def test_effect_reference():

    result = describe_effect(
        [0.25, 0.5, 0.25, 0.5]
    )

    assert result["mean_difference"] == 0.375
    assert result["percentage_point_difference"] == 37.5
    assert result["positive_cases"] == 4


def test_effect_direction_counts():

    result = describe_effect(
        [-0.5, 0.0, 0.5]
    )

    assert result["mean_difference"] == 0.0
    assert result["positive_cases"] == 1
    assert result["negative_cases"] == 1
    assert result["zero_cases"] == 1


def test_quantile_interpolation():

    assert linear_quantile(
        [0, 10], 0.25
    ) == 2.5


def test_bootstrap_constant_values():

    result = case_bootstrap_ci(
        [0.25] * 10,
        seed=42,
        draws=500,
    )

    assert result["lower"] == 0.25
    assert result["upper"] == 0.25


def test_bootstrap_reproducibility():

    values = [0.25, 0.5, -0.25, 0.0]

    first = case_bootstrap_ci(
        values,
        seed=42,
        draws=1000,
    )

    second = case_bootstrap_ci(
        values,
        seed=42,
        draws=1000,
    )

    assert first == second


def test_bootstrap_bounds():

    result = case_bootstrap_ci(
        [-0.25, 0.5, 0.75],
        seed=42,
        draws=1000,
    )

    assert -0.25 <= result["lower"] <= result["upper"] <= 0.75


@pytest.mark.parametrize("values", [[], [0.5]])
def test_bootstrap_insufficient_pairs(values):

    result = case_bootstrap_ci(
        values,
        seed=42,
        draws=500,
    )

    assert result["lower"] is None
    assert result["upper"] is None


@pytest.mark.parametrize("n", [8, 20, 40, 100])
def test_zero_event_reference(n):

    result = zero_event_upper_bound(
        [False] * n
    )

    assert result["upper_bound"] == pytest.approx(
        1 - 0.05 ** (1 / n)
    )


def test_zero_event_nonzero_rejected():

    with pytest.raises(ValueError):
        zero_event_upper_bound([False, True])


def test_zero_event_unknown_rejected():

    with pytest.raises(TypeError):
        zero_event_upper_bound([False, None])


def test_zero_event_empty_rejected():

    with pytest.raises(ValueError):
        zero_event_upper_bound([])


def test_zero_event_bound_decreases_with_n():

    first = zero_event_upper_bound(
        [False] * 20
    )

    second = zero_event_upper_bound(
        [False] * 40
    )

    assert second["upper_bound"] < first["upper_bound"]
