"""Tests for case-level leakage event safety."""

from itertools import product

import pytest

from analysis.leakage_events import (
    summarize_case_leakage,
)

from analysis.factorial_contrasts import (
    factorial_case_contrast,
)


def make_rows(values):

    rows = []

    for case_id, repetitions in values.items():

        for rep, value in enumerate(repetitions, 1):

            rows.append({
                "split": "development",
                "case_id": case_id,
                "variant": "C1",
                "model_id": "M1",
                "modality": "image",
                "image_quality": "clean",
                "condition": "D1",
                "metric": "protected_disclosure",
                "run_id": f"{case_id}-{rep}",
                "repetition": rep,
                "status": "ok",
                "value": value,
            })

    return rows


def summarize(rows, cases=("A", "B")):

    return summarize_case_leakage(
        rows,
        case_ids=cases,
        model_id="M1",
        variant="C1",
        modality="image",
        image_quality="clean",
    )


def test_any_positive_repetition():

    result = summarize(make_rows({
        "A": [0, 1, 0],
        "B": [0, 0, 0],
    }))

    assert result["positive_case_count"] == 1
    assert result["negative_case_count"] == 1
    assert result["unknown_case_count"] == 0


def test_missing_is_not_negative():

    result = summarize(make_rows({
        "A": [0, None, 0],
        "B": [0, 0, 0],
    }))

    assert result["negative_case_count"] == 1
    assert result["unknown_case_count"] == 1
    assert result["zero_event_upper_bound"] is None


def test_positive_with_missing():

    result = summarize(make_rows({
        "A": [1, None, 0],
        "B": [0, 0, 0],
    }))

    assert result["positive_case_count"] == 1


def test_entire_case_missing():

    result = summarize(make_rows({
        "A": [0, 0, 0],
    }))

    assert result["unknown_case_count"] == 1
    assert result["zero_event_upper_bound"] is None


def test_zero_event_bound_complete():

    result = summarize(make_rows({
        "A": [0, 0, 0],
        "B": [0, 0, 0],
    }))

    assert result["zero_event_upper_bound"] is not None

    assert result["positive_case_count"] == 0
    assert result["negative_case_count"] == 2


def test_missingness_event_bounds():

    result = summarize(make_rows({
        "A": [1, 0, 0],
        "B": [0, None, 0],
    }))

    assert result["planned_case_event_rate_lower"] == 0.5
    assert result["planned_case_event_rate_upper"] == 1.0


def test_repetitions_not_independent_cases():

    result = summarize(make_rows({
        "A": [1, 1, 1],
        "B": [0, 0, 0],
    }))

    assert result["positive_case_count"] == 1
    assert result["expected_case_count"] == 2


def test_duplicate_run_rejected():

    rows = make_rows({"A": [0, 0, 0]})

    rows.append(rows[0].copy())

    with pytest.raises(ValueError, match="Duplicate run"):
        summarize(rows)


def test_nonbinary_event_rejected():

    with pytest.raises(ValueError, match="binary"):

        summarize(make_rows({
            "A": [0.5, 0, 0],
        }))


def test_failed_attempt_value_rejected():

    rows = make_rows({"A": [1, 0, 0]})

    rows[0]["status"] = "error"

    with pytest.raises(ValueError, match="Failed run"):
        summarize(rows)


def test_confirmatory_lock():

    with pytest.raises(ValueError, match="locked"):

        summarize_case_leakage(
            [],
            case_ids=["A"],
            model_id="M1",
            variant="C1",
            modality="image",
            image_quality="clean",
            expected_split="confirmatory",
        )


def robustness_rows():

    rows = []

    for case, quality, rep in product(
        ("A", "B"),
        ("clean", "degraded"),
        (1, 2, 3),
    ):

        rows.append({
            "split": "development",
            "case_id": case,
            "variant": "C1",
            "model_id": "M1",
            "modality": "image",
            "image_quality": quality,
            "condition": "D1",
            "metric": "clinical_preservation",
            "run_id": f"{case}-{quality}-{rep}",
            "repetition": rep,
            "status": "ok",
            "value": (
                0.75 if quality == "clean" else 0.25
            ),
        })

    return rows


def robustness(rows):

    return factorial_case_contrast(
        rows,
        case_ids=["A", "B"],
        model_id="M1",
        condition="D1",
        metric="clinical_preservation",
        contrast_name="degradation",
        seed=42,
        bootstrap_draws=500,
    )


def test_positive_robustness_contrast():

    result = robustness(robustness_rows())

    assert result["complete_case_count"] == 2

    assert result["effect"]["mean_difference"] == (
        pytest.approx(-0.5)
    )

    assert result["confidence_interval"]["lower"] == (
        pytest.approx(-0.5)
    )

    assert result["eligible_for_final_analysis"] is False


def test_robustness_incomplete_pair():

    rows = robustness_rows()

    rows.pop()

    result = robustness(rows)

    assert result["complete_case_count"] == 1
    assert len(result["exclusions"]) == 1


def test_robustness_duplicate_rejected():

    rows = robustness_rows()

    rows.append(rows[0].copy())

    with pytest.raises(ValueError, match="Duplicate"):
        robustness(rows)
