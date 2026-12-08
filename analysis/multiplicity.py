"""Holm family-wise error-rate correction."""

from math import isfinite


def holm_adjust(p_values, *, alpha=0.05):
    """Adjust a fixed family of hypotheses.

    Undefined tests remain undefined in the output.
    They occupy a conservative p=1 position internally
    so missing tests do not shrink the planned family.
    """

    if not isinstance(p_values, dict) or not p_values:
        raise ValueError("Expected nonempty hypothesis family")

    if (
        isinstance(alpha, bool)
        or not isinstance(alpha, (int, float))
        or not 0 < alpha < 1
    ):
        raise ValueError("Invalid alpha")

    for hypothesis, value in p_values.items():

        if not isinstance(hypothesis, str) or not hypothesis:
            raise ValueError("Invalid hypothesis identifier")

        if value is None:
            continue

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isfinite(value)
            or not 0 <= value <= 1
        ):
            raise ValueError("Invalid p-value")

    ranked = sorted(
        p_values.items(),
        key=lambda item: (
            1.0 if item[1] is None else item[1],
            item[0],
        ),
    )

    m = len(ranked)
    previous = 0.0
    adjusted = {}

    for i, (hypothesis, value) in enumerate(ranked):

        effective = 1.0 if value is None else value

        corrected = min(
            1.0,
            max(previous, (m - i) * effective),
        )

        previous = corrected

        adjusted[hypothesis] = {
            "raw_p_value": value,
            "adjusted_p_value": (
                None if value is None else corrected
            ),
            "reject_null": (
                None if value is None
                else corrected <= alpha
            ),
            "status": (
                "not_estimable"
                if value is None else "estimated"
            ),
        }

    return {
        "method": "holm",
        "alpha": alpha,
        "family_size": m,
        "estimable_count": sum(
            value is not None
            for value in p_values.values()
        ),
        "hypotheses": adjusted,
    }
