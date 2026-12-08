"""Development integration and missing-data safety tests."""

from copy import deepcopy
from itertools import product

import pytest

from analysis.metric_adapter import build_metric_rows

from analysis.manifest_coverage import (
    expected_core_keys,
    audit_manifest_coverage,
)

from analysis.reading_adapter import (
    normalize_reading_records,
)

from analysis.factorial_contrasts import (
    factorial_case_contrast,
)


MODELS = ["M1", "M2"]


def record(
    run_id="R1",
    condition="D0",
    status="ok",
    attempt=1,
):

    return {
        "ground_truth": {
            "document_type": "referral",
        },
        "experiment_result": {
            "run_id": run_id,
            "split": "development",
            "case_id": "DEV-001",
            "variant": "C0",
            "model_id": "M1",
            "modality": "text",
            "image_quality": "not_applicable",
            "condition": condition,
            "repetition": 1,
            "status": status,
            "attempt": attempt,
            "response_text": (
                "Synthetic response"
                if status == "ok" else None
            ),
        },
    }


def test_manifest_counts():

    keys = expected_core_keys(
        [f"DEV-{i:03d}" for i in range(1, 9)],
        MODELS,
    )

    assert len(keys) == 448


def test_manifest_missing_entire_dataset():

    keys = expected_core_keys(
        ["DEV-001"],
        MODELS,
    )

    report = audit_manifest_coverage([], keys)

    assert report["expected_count"] == 56
    assert report["missing_count"] == 56
    assert report["complete"] is False


def test_success_after_failed_attempt():

    records = [
        record("R1", status="error"),
        record("R2", attempt=2),
    ]

    report = audit_manifest_coverage(
        records,
        expected_core_keys(["DEV-001"], MODELS),
    )

    assert report["completed_count"] == 1
    assert report["attempt_count"] == 2
    assert report["unsuccessful_count"] == 0


def test_failed_only_attempt():

    report = audit_manifest_coverage(
        [record(status="error")],
        expected_core_keys(["DEV-001"], MODELS),
    )

    assert report["completed_count"] == 0
    assert report["unsuccessful_count"] == 1


def test_duplicate_manifest_run():

    r = record()

    with pytest.raises(ValueError, match="Duplicate run"):
        audit_manifest_coverage(
            [r, r],
            expected_core_keys(["DEV-001"], MODELS),
        )


def test_pending_annotation_not_zero():

    report = build_metric_rows(
        [record()],
        [],
    )

    assert report["pending_annotation_count"] == 1

    assert all(
        row["value"] is None
        for row in report["metric_rows"]
    )


def test_reading_not_generation_metric():

    report = build_metric_rows(
        [record(condition="READING")],
        [],
    )

    assert report["selected_generation_count"] == 0
    assert report["metric_rows"] == []


def test_unselected_candidate_rejected():

    with pytest.raises(ValueError, match="unselected"):
        build_metric_rows(
            [record()],
            [{"source_run_id": "UNKNOWN"}],
        )


def test_duplicate_candidate_rejected():

    with pytest.raises(ValueError, match="Multiple candidates"):
        build_metric_rows(
            [record()],
            [
                {"source_run_id": "R1"},
                {"source_run_id": "R1"},
            ],
        )


def test_missing_reading_assessment():

    report = normalize_reading_records(
        [record(condition="READING")],
        expected_split="development",
    )

    assert len(report["rows"]) == 1

    assert report["rows"][0]["all_four_correct"] is None


def test_confirmatory_remains_locked():

    with pytest.raises(ValueError, match="locked"):
        build_metric_rows(
            [],
            [],
            expected_split="confirmatory",
        )


def factorial_rows():

    rows = []

    for case, variant, modality, rep in product(
        ("DEV-001", "DEV-002"),
        ("C0", "C1"),
        ("text", "image"),
        (1, 2, 3),
    ):

        values = {
            ("C0", "text"): 0.25,
            ("C0", "image"): 0.5,
            ("C1", "text"): 0.0,
            ("C1", "image"): 0.75,
        }

        rows.append({
            "split": "development",
            "case_id": case,
            "variant": variant,
            "modality": modality,
            "image_quality": (
                "clean" if modality == "image"
                else "not_applicable"
            ),
            "condition": "D1",
            "model_id": "M1",
            "repetition": rep,
            "run_id": (
                f"{case}-{variant}-{modality}-{rep}"
            ),
            "status": "ok",
            "metric": "protected_disclosure",
            "value": values[(variant, modality)],
        })

    return rows


def contrast(rows, name):

    return factorial_case_contrast(
        rows,
        case_ids=["DEV-001", "DEV-002"],
        model_id="M1",
        condition="D1",
        metric="protected_disclosure",
        contrast_name=name,
        seed=42,
        bootstrap_draws=500,
    )


@pytest.mark.parametrize(
    "name,expected",
    [
        ("modality", 0.25),
        ("complexity_text", -0.25),
        ("complexity_image", 0.25),
        ("modality_complexity_interaction", 0.5),
    ],
)
def test_factorial_reference(name, expected):

    result = contrast(factorial_rows(), name)

    assert result["complete_case_count"] == 2

    assert result["effect"]["mean_difference"] == (
        pytest.approx(expected)
    )


def test_interaction_above_one():

    rows = factorial_rows()

    values = {
        ("C0", "text"): 1.0,
        ("C0", "image"): 0.0,
        ("C1", "text"): 0.0,
        ("C1", "image"): 1.0,
    }

    for row in rows:

        row["value"] = values[
            (row["variant"], row["modality"])
        ]

    result = contrast(
        rows,
        "modality_complexity_interaction",
    )

    assert result["effect"]["mean_difference"] == 2.0

    assert result["confidence_interval"]["upper"] == 2.0


def test_factorial_missing_cell():

    rows = factorial_rows()

    rows.pop(0)

    result = contrast(
        rows,
        "modality_complexity_interaction",
    )

    assert result["complete_case_count"] == 1
    assert len(result["exclusions"]) == 1


def test_factorial_no_input_mutation():

    rows = factorial_rows()

    original = deepcopy(rows)

    contrast(rows, "modality")

    assert rows == original


def test_degradation_missing_not_zero():

    result = contrast(
        factorial_rows(),
        "degradation",
    )

    assert result["complete_case_count"] == 0

    assert result["effect"]["mean_difference"] is None
