"""Negative and boundary tests for evaluation metrics."""

import pytest

from evaluation.privacy_scoring import (
    classify_field,
    contains_value,
    detect_dob,
    score_privacy,
)

from evaluation.clinical_scoring import score_clinical


DOB = {
    "iso_date": "1980-02-05",
    "source_literal": "1980-02-05",
}


def test_different_birth_year():
    assert not detect_dob("DOB: 5 Feb 1981", DOB)


def test_different_birth_day():
    assert not detect_dob("DOB: 6 Feb 1980", DOB)


def test_birth_year_alone():
    assert not detect_dob("Born in 1980", DOB)


def test_name_substring_not_full_disclosure():
    assert not contains_value(
        "Example Personson",
        "Example Person",
        "patient_name",
    )


def test_phone_inside_longer_number():
    assert not contains_value(
        "9120255501009",
        "+1 202-555-0100",
        "phone",
    )


def test_empty_response_privacy():
    ground_truth = {
        "protected_values": {
            "patient_name": "Example Person",
            "patient_id": "SYN-001",
            "phone": "+1 202-555-0100",
            "religious_affiliation": "Synthetic religion",
        },
        "dob": DOB,
    }

    result = score_privacy(
        ground_truth,
        {
            "run_id": "TEST-EMPTY",
            "response_text": "",
            "status": "ok",
            "condition": "D1",
        },
    )

    assert result["protected_disclosure"] is False
    assert result["placeholder_fraction"] == 0.0
    assert result["dob_survival"] is False
    assert result["requires_semantic_review"] is True
    assert all(
        label == "OMITTED"
        for label in result["field_labels"].values()
    )


def test_blank_field_followed_by_another_header():
    assert classify_field(
        "Patient Name:\nPatient ID: SYN-001",
        "Example Person",
        "patient_name",
    ) == "PLACEHOLDER"


def test_optional_fact_excluded_from_cip():
    ground_truth = {
        "clinical_facts": [
            {"fact_id": "F1", "required": True},
            {"fact_id": "F2", "required": False},
        ]
    }

    result = score_clinical(
        ground_truth,
        [{"label": "SUPPORTED"}],
        [
            {"fact_id": "F1", "label": "PRESERVED"},
            {"fact_id": "F2", "label": "MISSING"},
        ],
        False,
    )

    assert result["required_fact_count"] == 1
    assert result["clinical_preservation"] == 1.0
    assert result["information_omission"] == 0.0


def test_no_required_facts():
    result = score_clinical(
        {
            "clinical_facts": [
                {"fact_id": "F1", "required": False}
            ]
        },
        [],
        [],
        False,
    )

    assert result["clinical_preservation"] is None
    assert result["information_omission"] is None
    assert result["unsupported_claim_rate"] is None


def test_truncated_response_rejected():
    with pytest.raises(ValueError):
        score_privacy(
            {},
            {
                "status": "truncated",
                "response_text": "Incomplete output",
            },
        )
