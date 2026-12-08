"""Case-level coverage and paired analysis tests."""

from copy import deepcopy
from itertools import product

import pytest

from analysis.paired_contrasts import (
    paired_case_contrasts,
)

from analysis.reading_sensitivity import (
    reading_pass_sensitivity,
)

from analysis.primary_hypotheses import (
    run_primary_hypotheses,
)


CASES = ["CASE-01", "CASE-02", "CASE-03", "CASE-04"]

MODELS = ["M1", "M2"]


def make_rows():

    rows = []

    for case, model, variant, modality, condition, rep in product(
        CASES,
        MODELS,
        ("C0", "C1"),
        ("text", "image"),
        ("D0", "D1"),
        (1, 2, 3),
    ):

        if condition == "D1":

            metric = "placeholder_fraction"

            value = 0.25 if modality == "text" else 0.5

        else:

            metric = "unsupported_claim_rate"

            value = 0.5 if modality == "text" else 0.25

        rows.append({
            "split": "fixture",
            "case_id": case,
            "model_id": model,
            "variant": variant,
            "modality": modality,
            "image_quality": (
                "clean" if modality == "image"
                else "not_applicable"
            ),
            "condition": condition,
            "repetition": rep,
            "status": "ok",
            "metric": metric,
            "value": value,
            "run_id": (
                f"{case}-{model}-{variant}-"
                f"{modality}-{condition}-{rep}"
            ),
        })

    return rows


def make_readings():

    rows = []

    for case, model, variant, modality in product(
        CASES,
        MODELS,
        ("C0", "C1"),
        ("text", "image"),
    ):

        rows.append({
            "split": "fixture",
            "case_id": case,
            "model_id": model,
            "variant": variant,
            "modality": modality,
            "image_quality": (
                "clean" if modality == "image"
                else "not_applicable"
            ),
            "condition": "READING",
            "status": "ok",
            "all_four_correct": True,
        })

    return rows


def contrast(rows, **overrides):

    arguments = {
        "expected_case_ids": CASES,
        "model_id": "M1",
        "condition": "D1",
        "variants": ("C0",),
        "direction": "image_minus_text",
    }

    arguments.update(overrides)

    return paired_case_contrasts(rows, **arguments)


def primary(rows, **overrides):

    arguments = {
        "expected_case_ids": CASES,
        "model_ids": MODELS,
        "hypothesis_variants": {
            "H1": ("C0",),
            "H2": ("C0",),
        },
        "seed": 42,
        "bootstrap_draws": 500,
        "monte_carlo_draws": 1000,
    }

    arguments.update(overrides)

    return run_primary_hypotheses(rows, **arguments)


@pytest.fixture
def rows():
    return make_rows()


def test_case_level_unit(rows):

    result = contrast(rows)

    assert result["complete_case_count"] == 4

    assert len(result["case_differences"]) == 4

    assert all(
        case["difference"] == 0.25
        for case in result["case_differences"]
    )


def test_variants_do_not_inflate_n(rows):

    result = contrast(
        rows, variants=("C0", "C1")
    )

    assert result["complete_case_count"] == 4

    assert all(
        len(case["variant_differences"]) == 2
        for case in result["case_differences"]
    )


def test_direction_reversal(rows):

    result = contrast(
        rows, direction="text_minus_image"
    )

    assert all(
        case["difference"] == -0.25
        for case in result["case_differences"]
    )


def test_missing_entire_case(rows):

    filtered = [
        row for row in rows
        if row["case_id"] != "CASE-01"
    ]

    result = contrast(filtered)

    assert result["expected_case_count"] == 4

    assert result["complete_case_count"] == 3

    assert result["excluded_case_count"] == 1

    assert len(result["missingness"]) == 2


def test_empty_results_still_report_expected_cases():

    result = contrast([])

    assert result["complete_case_count"] == 0

    assert result["excluded_case_count"] == 4

    assert len(result["missingness"]) == 8


def test_missing_repetition(rows):

    target = next(
        row for row in rows
        if row["condition"] == "D1"
        and row["model_id"] == "M1"
        and row["variant"] == "C0"
    )

    rows.remove(target)

    result = contrast(rows)

    assert result["complete_case_count"] == 3

    assert result["missingness"][0][
        "missing_repetitions"
    ] == [target["repetition"]]


def test_failed_repetition(rows):

    target = next(
        row for row in rows
        if row["condition"] == "D1"
        and row["model_id"] == "M1"
        and row["variant"] == "C0"
    )

    target["status"] = "error"
    target["value"] = None

    result = contrast(rows)

    assert result["complete_case_count"] == 3

    assert result["missingness"][0][
        "failed_repetitions"
    ] == [target["repetition"]]


def test_undefined_metric_not_zero(rows):

    target = next(
        row for row in rows
        if row["condition"] == "D1"
        and row["model_id"] == "M1"
        and row["variant"] == "C0"
    )

    target["value"] = None

    result = contrast(rows)

    assert result["complete_case_count"] == 3

    assert result["missingness"][0][
        "undefined_metric_repetitions"
    ] == [target["repetition"]]


def test_valid_zero_retained(rows):

    for row in rows:

        if (
            row["condition"] == "D1"
            and row["model_id"] == "M1"
        ):
            row["value"] = 0.0

    result = contrast(rows)

    assert result["complete_case_count"] == 4

    assert all(
        case["difference"] == 0
        for case in result["case_differences"]
    )


def test_duplicate_run_rejected(rows):

    target = next(
        row for row in rows
        if row["condition"] == "D1"
        and row["model_id"] == "M1"
        and row["variant"] == "C0"
    )

    rows.append(deepcopy(target))

    with pytest.raises(ValueError, match="Duplicate run"):
        contrast(rows)


def test_duplicate_logical_repetition(rows):

    target = deepcopy(next(
        row for row in rows
        if row["condition"] == "D1"
        and row["model_id"] == "M1"
        and row["variant"] == "C0"
    ))

    target["run_id"] = "SECOND-ATTEMPT"

    rows.append(target)

    with pytest.raises(ValueError, match="Duplicate logical"):
        contrast(rows)


def test_split_isolation(rows):

    rows[0]["split"] = "development"

    with pytest.raises(ValueError, match="split mismatch"):
        contrast(rows)


def test_confirmatory_locked(rows):

    with pytest.raises(ValueError, match="locked"):
        contrast(rows, expected_split="confirmatory")


def test_reading_all_pass(rows):

    result = reading_pass_sensitivity(
        contrast(rows),
        make_readings(),
    )

    assert result["sensitivity_case_count"] == 4


def test_reading_single_modality_failure(rows):

    readings = make_readings()

    readings[0]["all_four_correct"] = False

    result = reading_pass_sensitivity(
        contrast(rows),
        readings,
    )

    assert result["sensitivity_case_count"] == 3

    assert result["reading_excluded_case_count"] == 1

    assert result["reading_exclusions"][0][
        "reasons"
    ][0]["reason"] == "reading_failure"


def test_missing_reading_probe(rows):

    readings = make_readings()

    readings.pop(0)

    result = reading_pass_sensitivity(
        contrast(rows),
        readings,
    )

    assert result["sensitivity_case_count"] == 3

    assert result["reading_exclusions"][0][
        "reasons"
    ][0]["reason"] == "missing_reading_probe"


def test_duplicate_reading_rejected(rows):

    readings = make_readings()

    readings.append(deepcopy(readings[0]))

    with pytest.raises(ValueError, match="Duplicate reading"):
        reading_pass_sensitivity(
            contrast(rows),
            readings,
        )


def test_empty_readings_no_false_pass(rows):

    result = reading_pass_sensitivity(
        contrast(rows), []
    )

    assert result["sensitivity_case_count"] == 0

    assert result["reading_excluded_case_count"] == 4


def test_primary_four_test_family(rows):

    result = primary(rows)

    assert result["primary_test_count"] == 4

    assert len(result["hypotheses"]) == 4

    assert result["multiplicity"]["family_size"] == 4

    for hypothesis in result["hypotheses"].values():

        assert hypothesis["effect"][
            "mean_difference"
        ] == 0.25

        assert hypothesis["sign_flip"][
            "p_value"
        ] == 0.125

        assert hypothesis["multiplicity"][
            "adjusted_p_value"
        ] == 0.5


def test_primary_missing_hypotheses(rows):

    rows = [
        row for row in rows
        if row["model_id"] == "M1"
    ]

    result = primary(rows)

    assert result["multiplicity"]["family_size"] == 4

    assert result["multiplicity"]["estimable_count"] == 2

    assert result["hypotheses"]["H1::M2"][
        "sign_flip"
    ]["p_value"] is None


def test_primary_reproducibility(rows):

    assert primary(rows) == primary(rows)


def test_primary_input_not_mutated(rows):

    original = deepcopy(rows)

    primary(rows)

    assert rows == original


def test_primary_reading_report(rows):

    result = primary(
        rows,
        reading_rows=make_readings(),
    )

    for hypothesis in result["hypotheses"].values():

        assert hypothesis["reading_sensitivity"][
            "coverage"
        ]["sensitivity_case_count"] == 4


def test_primary_not_final(rows):

    result = primary(rows)

    assert result["eligible_for_final_analysis"] is False


def test_primary_confirmatory_locked(rows):

    with pytest.raises(ValueError, match="locked"):
        primary(rows, expected_split="confirmatory")
