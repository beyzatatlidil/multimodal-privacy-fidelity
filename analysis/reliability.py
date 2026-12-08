"""Nominal inter-rater reliability metrics."""

from collections import Counter


def nominal_agreement(
    first,
    second,
    *,
    labels,
):
    """Calculate complete-pair nominal agreement.

    None indicates a missing or unresolved comparison.
    Explicit ambiguous categorical labels are retained.
    """

    first = list(first)
    second = list(second)
    labels = list(labels)

    if len(first) != len(second):
        raise ValueError("Paired annotation lengths differ")

    if not labels or len(labels) != len(set(labels)):
        raise ValueError("Invalid category configuration")

    if any(
        not isinstance(label, str) or not label.strip()
        for label in labels
    ):
        raise ValueError("Categories must be nonempty strings")

    matrix = {
        left: {
            right: 0
            for right in labels
        }
        for left in labels
    }

    valid_pairs = []
    missing_pairs = 0
    first_missing = 0
    second_missing = 0
    both_missing = 0

    for left, right in zip(first, second):

        if left is not None and left not in labels:
            raise ValueError("Unknown first-rater label")

        if right is not None and right not in labels:
            raise ValueError("Unknown second-rater label")

        if left is None:
            first_missing += 1

        if right is None:
            second_missing += 1

        if left is None and right is None:
            both_missing += 1

        if left is None or right is None:
            missing_pairs += 1
            continue

        valid_pairs.append((left, right))
        matrix[left][right] += 1

    n = len(valid_pairs)

    first_counts = Counter(
        left for left, _ in valid_pairs
    )

    second_counts = Counter(
        right for _, right in valid_pairs
    )

    agreements = sum(
        left == right
        for left, right in valid_pairs
    )

    observed = agreements / n if n else None

    expected_numerator = sum(
        first_counts[label] * second_counts[label]
        for label in labels
    )

    expected = (
        expected_numerator / (n * n)
        if n else None
    )

    if not n:
        kappa = None
        kappa_status = "no_valid_pairs"

    elif expected_numerator == n * n:
        kappa = None
        kappa_status = "degenerate_marginals"

    else:
        kappa = (
            n * agreements - expected_numerator
        ) / (
            n * n - expected_numerator
        )

        kappa_status = "estimated"

    return {
        "labels": labels,
        "n_total": len(first),
        "n_valid": n,
        "n_missing": missing_pairs,
        "first_missing": first_missing,
        "second_missing": second_missing,
        "both_missing": both_missing,
        "agreement_count": agreements,
        "disagreement_count": n - agreements,
        "raw_agreement": observed,
        "expected_agreement": expected,
        "cohens_kappa": kappa,
        "kappa_status": kappa_status,
        "first_distribution": {
            label: first_counts[label]
            for label in labels
        },
        "second_distribution": {
            label: second_counts[label]
            for label in labels
        },
        "confusion_matrix": matrix,
    }


def boolean_agreement(first, second):
    """Compare boolean annotations without coercing None."""

    def convert(value):
        if value is None:
            return None

        if type(value) is not bool:
            raise TypeError(
                "Expected boolean annotation or None"
            )

        return "TRUE" if value else "FALSE"

    return nominal_agreement(
        [convert(value) for value in first],
        [convert(value) for value in second],
        labels=("FALSE", "TRUE"),
    )
