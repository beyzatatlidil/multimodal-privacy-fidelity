"""Reproducible paired statistical inference."""

from itertools import product
from math import isfinite, fsum
from random import Random
from statistics import mean


def validate_differences(values):

    values = list(values)

    for value in values:

        if isinstance(value, bool):
            raise TypeError("Invalid paired difference")

        if not isinstance(value, (int, float)):
            raise TypeError("Invalid paired difference")

        if not isfinite(value):
            raise ValueError("Non-finite paired difference")

        if not -1 <= value <= 1:
            raise ValueError("Difference outside [-1, 1]")

    return values


def validate_seed(seed):

    if type(seed) is not int:
        raise TypeError("Seed must be an integer")


def validate_positive_integer(value, field):

    if type(value) is not int or value < 1:
        raise ValueError(f"Invalid {field}")


def paired_sign_flip(
    differences,
    *,
    seed,
    exact_limit=16,
    monte_carlo_draws=100000,
):
    """Two-sided sign-flip test for paired mean differences."""

    values = validate_differences(differences)

    validate_seed(seed)

    validate_positive_integer(
        exact_limit, "exact enumeration limit"
    )

    validate_positive_integer(
        monte_carlo_draws, "Monte Carlo draws"
    )

    if exact_limit > 20:
        raise ValueError("Exact enumeration limit too large")

    n = len(values)

    if n < 2:
        return {
            "n_cases": n,
            "mean_difference": mean(values) if n else None,
            "p_value": None,
            "method": "insufficient_pairs",
            "draws": 0,
            "extreme_count": None,
            "seed": seed,
        }

    observed = abs(fsum(values))

    # Use the sum rather than the mean because all
    # sign patterns share the same denominator.
    nonzero = [value for value in values if value != 0]

    tolerance = 1e-12 * max(observed, fsum(
        abs(value) for value in nonzero
    ))

    extreme = 0

    if len(nonzero) <= exact_limit:

        draws = 2 ** len(nonzero)

        for signs in product(
            (-1, 1),
            repeat=len(nonzero),
        ):

            statistic = abs(fsum(
                sign * value
                for sign, value in zip(signs, nonzero)
            ))

            if statistic + tolerance >= observed:
                extreme += 1

        p_value = extreme / draws

        method = "exact_sign_flip"

    else:

        rng = Random(seed)

        draws = monte_carlo_draws

        for _ in range(draws):

            statistic = abs(fsum(
                value if rng.getrandbits(1) else -value
                for value in nonzero
            ))

            if statistic + tolerance >= observed:
                extreme += 1

        # Plus-one correction avoids zero Monte Carlo p-values.
        p_value = (extreme + 1) / (draws + 1)

        method = "monte_carlo_sign_flip"

    return {
        "n_cases": n,
        "nonzero_case_count": len(nonzero),
        "mean_difference": mean(values),
        "p_value": p_value,
        "method": method,
        "draws": draws,
        "extreme_count": extreme,
        "seed": seed,
        "alternative": "two_sided",
        "assumption": "sign_exchangeability_under_null",
    }
