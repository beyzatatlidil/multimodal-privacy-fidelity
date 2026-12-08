"""Unit tests for nominal reliability calculations."""

import pytest

from analysis.reliability import (
    nominal_agreement,
    boolean_agreement,
)


LABELS = ("A", "B")


def agreement(first, second):
    return nominal_agreement(
        first, second, labels=LABELS
    )


def test_known_reference_example():

    result = agreement(
        ["A"] * 50 + ["B"] * 50,
        ["A"] * 45 + ["B"] * 5
        + ["A"] * 10 + ["B"] * 40,
    )

    assert result["n_valid"] == 100

    assert result["raw_agreement"] == pytest.approx(0.85)

    assert result["cohens_kappa"] == pytest.approx(0.70)

    assert result["confusion_matrix"] == {
        "A": {"A": 45, "B": 5},
        "B": {"A": 10, "B": 40},
    }


def test_perfect_agreement():
    result = agreement(["A", "B"], ["A", "B"])

    assert result["raw_agreement"] == 1.0
    assert result["cohens_kappa"] == 1.0


def test_complete_disagreement():
    result = agreement(["A", "B"], ["B", "A"])

    assert result["raw_agreement"] == 0.0
    assert result["cohens_kappa"] == -1.0


def test_chance_agreement():
    result = agreement(
        ["A", "A", "B", "B"],
        ["A", "B", "A", "B"],
    )

    assert result["raw_agreement"] == 0.5
    assert result["cohens_kappa"] == 0.0


def test_single_category_degenerate():
    result = agreement(
        ["A", "A"], ["A", "A"]
    )

    assert result["raw_agreement"] == 1.0
    assert result["cohens_kappa"] is None
    assert result["kappa_status"] == "degenerate_marginals"


def test_empty_pairs():
    result = agreement([], [])

    assert result["raw_agreement"] is None
    assert result["cohens_kappa"] is None
    assert result["kappa_status"] == "no_valid_pairs"


def test_all_missing_pairs():
    result = agreement(
        [None, None],
        [None, "A"],
    )

    assert result["n_valid"] == 0
    assert result["n_missing"] == 2
    assert result["raw_agreement"] is None


def test_partial_missing_pairs():
    result = agreement(
        ["A", None, "B", None],
        ["A", "B", None, None],
    )

    assert result["n_valid"] == 1
    assert result["n_missing"] == 3
    assert result["first_missing"] == 2
    assert result["second_missing"] == 2
    assert result["both_missing"] == 1


def test_missing_pairs_not_disagreements():
    result = agreement(
        ["A", None],
        ["A", "B"],
    )

    assert result["agreement_count"] == 1
    assert result["disagreement_count"] == 0


def test_length_mismatch():
    with pytest.raises(ValueError, match="lengths"):
        agreement(["A"], ["A", "B"])


def test_unknown_first_label():
    with pytest.raises(ValueError, match="first-rater"):
        agreement(["UNKNOWN"], ["A"])


def test_unknown_second_label():
    with pytest.raises(ValueError, match="second-rater"):
        agreement(["A"], ["UNKNOWN"])


def test_unknown_label_not_hidden_by_missing():
    with pytest.raises(ValueError):
        agreement([None], ["UNKNOWN"])


def test_duplicate_categories():
    with pytest.raises(ValueError):
        nominal_agreement(
            [], [], labels=["A", "A"]
        )


def test_empty_categories():
    with pytest.raises(ValueError):
        nominal_agreement(
            [], [], labels=[]
        )


def test_multicategory_agreement():
    result = nominal_agreement(
        ["A", "B", "C"],
        ["A", "B", "C"],
        labels=["A", "B", "C"],
    )

    assert result["cohens_kappa"] == 1.0


def test_explicit_ambiguity_retained():
    result = nominal_agreement(
        ["A", "AMBIGUOUS"],
        ["A", "AMBIGUOUS"],
        labels=["A", "AMBIGUOUS"],
    )

    assert result["n_valid"] == 2
    assert result["raw_agreement"] == 1.0


def test_unused_categories_in_matrix():
    result = nominal_agreement(
        ["A"], ["A"],
        labels=["A", "B", "C"],
    )

    assert result["confusion_matrix"]["C"]["B"] == 0


def test_boolean_agreement():
    result = boolean_agreement(
        [True, False],
        [True, False],
    )

    assert result["cohens_kappa"] == 1.0


def test_nullable_boolean():
    result = boolean_agreement(
        [True, None],
        [True, False],
    )

    assert result["n_valid"] == 1
    assert result["n_missing"] == 1


@pytest.mark.parametrize("invalid", [0, 1, "False", "True"])
def test_invalid_boolean(invalid):
    with pytest.raises(TypeError):
        boolean_agreement(
            [invalid], [False]
        )


def test_symmetry():
    first = ["A", "A", "B", "B"]
    second = ["A", "B", "B", "B"]

    forward = agreement(first, second)
    reverse = agreement(second, first)

    assert forward["cohens_kappa"] == reverse["cohens_kappa"]

    assert forward["raw_agreement"] == reverse["raw_agreement"]
