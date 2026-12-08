"""Exact one-sided upper bound for zero independent events."""

from math import log, expm1


def zero_event_upper_bound(events, *, confidence=0.95):
    """Accept exactly one known boolean event per case."""

    events = list(events)

    if not events:
        raise ValueError("No independent cases")

    if any(type(event) is not bool for event in events):
        raise TypeError("Case events must be known booleans")

    if (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not 0 < confidence < 1
    ):
        raise ValueError("Invalid confidence level")

    count = sum(events)

    if count != 0:
        raise ValueError(
            "Zero-event bound requires zero observed events"
        )

    n = len(events)

    alpha = 1 - confidence

    upper = -expm1(log(alpha) / n)

    return {
        "n_cases": n,
        "event_count": 0,
        "observed_rate": 0.0,
        "confidence": confidence,
        "upper_bound": upper,
        "method": "exact_zero_event_binomial",
        "analysis_unit": "independent_case",
    }
