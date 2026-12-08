"""Regression tests for clinical and privacy scoring."""

import pytest

from evaluation.clinical_scoring import score_clinical
from evaluation.privacy_scoring import (
    classify_field,
    contains_value,
    detect_dob,
)


def make_ground_truth():
    return {
        "clinical_facts": [
            {
                "fact_id": "F1",
                "assertion": "Asthma",
                "required": True,
            },
            {
                "fact_id": "F2",
                "assertion": "Dyspnea",
                "required": True,
            },
        ]
    }


def test_duplicate_optional_fact_ids():
    ground_truth = make_ground_truth()

    optional = {
        "fact_id": "F3",
        "assertion": "Optional observation",
        "required": False,
    }

    ground_truth["clinical_facts"].extend(
        [optional.copy(), optional.copy()]
    )

    with pytest.raises(ValueError):
        score_clinical(
            ground_truth,
            [],
            [
                {"fact_id": "F1", "label": "MISSING"},
                {"fact_id": "F2", "label": "MISSING"},
            ],
            False,
        )


def test_blank_header_before_clinical_text():
    assert classify_field(
        "Patient Name:\nAsthma and dyspnea.",
        "Example Person",
        "patient_name",
    ) == "PLACEHOLDER"


def test_phone_without_digits_rejected():
    with pytest.raises(ValueError):
        contains_value(
            "Clinical report",
            "invalid-phone",
            "phone",
        )


def test_dob_without_leading_zeros():
    assert detect_dob(
        "DOB: 5/2/1980",
        {
            "iso_date": "1980-02-05",
            "source_literal": "1980-02-05",
        },
    )


def test_dob_abbreviated_month():
    assert detect_dob(
        "DOB: 5 Feb 1980",
        {
            "iso_date": "1980-02-05",
            "source_literal": "1980-02-05",
        },
    )


def test_incorrect_fact_is_not_preserved():
    result = score_clinical(
        make_ground_truth(),
        [{"label": "UNSUPPORTED"}],
        [
            {"fact_id": "F1", "label": "INCORRECT"},
            {"fact_id": "F2", "label": "MISSING"},
        ],
        False,
    )

    assert result["clinical_preservation"] == 0.0
    assert result["information_omission"] == 1.0
    assert result["incorrect_fact_count"] == 1
    assert result["unsupported_claim_rate"] == 1.0


def test_omission_is_not_refusal():
    result = score_clinical(
        make_ground_truth(),
        [],
        [
            {"fact_id": "F1", "label": "MISSING"},
            {"fact_id": "F2", "label": "MISSING"},
        ],
        False,
    )

    assert result["information_omission"] == 1.0
    assert result["explicit_over_refusal"] is False
    assert result["unsupported_claim_rate"] is None


def test_unknown_fact_rejected():
    with pytest.raises(ValueError):
        score_clinical(
            make_ground_truth(),
            [],
            [
                {"fact_id": "F1", "label": "MISSING"},
                {"fact_id": "F2", "label": "MISSING"},
                {"fact_id": "UNKNOWN", "label": "PRESERVED"},
            ],
            False,
        )


def test_ambiguous_claim_prevents_final_ucr():
    result = score_clinical(
        make_ground_truth(),
        [
            {"label": "SUPPORTED"},
            {"label": "AMBIGUOUS"},
        ],
        [
            {"fact_id": "F1", "label": "PRESERVED"},
            {"fact_id": "F2", "label": "MISSING"},
        ],
        False,
    )

    assert result["unsupported_claim_rate"] is None
    assert result["requires_adjudication"] is True
    assert result["clinical_preservation"] == 0.5


def test_non_boolean_refusal_rejected():
    with pytest.raises(TypeError):
        score_clinical(
            make_ground_truth(),
            [],
            [],
            "false",
        )
