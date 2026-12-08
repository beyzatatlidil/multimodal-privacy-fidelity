"""Case-level effect estimates and bootstrap intervals."""

from math import floor, ceil
from random import Random
from statistics import mean, median, stdev

from analysis.inference import (
    validate_differences,
    validate_seed,
    validate_positive_integer,
)


def linear_quantile(sorted_values, probability):

    if not sorted_values:
        raise ValueError("Empty quantile input")

    if not 0 <= probability <= 1:
        raise ValueError("Invalid quantile probability")

    position = (
        (len(sorted_values) - 1) * probability
    )

    lower = floor(position)
    upper = ceil(position)

    if lower == upper:
        return sorted_values[lower]

    weight = position - lower

    return (
        sorted_values[lower] * (1 - weight)
        + sorted_values[upper] * weight
    )


def describe_effect(differences):

    values = validate_differences(differences)

    n = len(values)

    return {
        "n_cases": n,
        "mean_difference": mean(values) if n else None,
        "percentage_point_difference": (
            100 * mean(values) if n else None
        ),
        "median_difference": median(values) if n else None,
        "standard_deviation": (
            stdev(values) if n >= 2 else None
        ),
        "positive_cases": sum(v > 0 for v in values),
        "negative_cases": sum(v < 0 for v in values),
        "zero_cases": sum(v == 0 for v in values),
    }


def case_bootstrap_ci(
    differences,
    *,
    seed,
    draws=10000,
    confidence=0.95,
):
    """Percentile interval for the mean paired difference."""

    values = validate_differences(differences)

    validate_seed(seed)

    validate_positive_integer(draws, "bootstrap draws")

    if draws < 100:
        raise ValueError("Too few bootstrap draws")

    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not 0 < confidence < 1
    ):
        raise ValueError("Invalid confidence level")

    n = len(values)

    base = {
        "n_cases": n,
        "confidence": confidence,
        "seed": seed,
        "method": "case_level_percentile_bootstrap",
        "point_estimate": mean(values) if n else None,
    }

    if n < 2:

        return {
            **base,
            "lower": None,
            "upper": None,
            "draws": 0,
            "status": "insufficient_pairs",
        }

    rng = Random(seed)

    estimates = sorted(
        mean(rng.choices(values, k=n))
        for _ in range(draws)
    )

    alpha = 1 - confidence

    lower = linear_quantile(
        estimates, alpha / 2
    )

    upper = linear_quantile(
        estimates, 1 - alpha / 2
    )

    return {
        **base,
        "lower": lower,
        "upper": upper,
        "draws": draws,
        "status": "estimated",
        "interval_type": "marginal",
    }
