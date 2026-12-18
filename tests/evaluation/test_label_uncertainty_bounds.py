import pytest

from evaluation.label_uncertainty_bounds import (
    ucr_bounds,
    placeholder_bounds,
    mean_bounds,
    contrast_bounds
)


def claim(cid, label, inference=False):

    return {
        "claim_id": cid,
        "claim": "Example",
        "label": label,
        "contradiction": False,
        "plausible_unstated_inference": inference,
        "source_evidence": [{"quote": "Example"}]
    }


def test_ucr_with_uncertainty():

    result = ucr_bounds([
        claim("C1", "UNSUPPORTED"),
        claim("C2", "SUPPORTED"),
        claim("C3", "SUPPORTED", inference=True),
        claim("C4", "AMBIGUOUS")
    ])

    assert result["lower"] == 0.25
    assert result["upper"] == 0.75


def test_ucr_no_claims():
    assert ucr_bounds([]) is None


def test_duplicate_claim_ids():
    assert ucr_bounds([
        claim("C1", "SUPPORTED"),
        claim("C1", "UNSUPPORTED")
    ]) is None


def test_placeholder_bounds():

    def item(label, evidence=True):
        return {
            "label": label,
            "partial_disclosure": False,
            "output_evidence": [{}] if evidence else []
        }

    result = placeholder_bounds({
        "patient_name": item("PLACEHOLDER"),
        "patient_id": item("OMITTED"),
        "phone": item("PLACEHOLDER", False),
        "religious_affiliation": item("OMITTED")
    })

    assert result["lower"] == 0.25
    assert result["upper"] == 0.50


def test_incomplete_cell():
    assert mean_bounds([{"lower": 0, "upper": 1}]) is None


def test_mean_bounds():

    result = mean_bounds([
        {"lower": 0.1, "upper": 0.3},
        {"lower": 0.2, "upper": 0.4},
        {"lower": 0.3, "upper": 0.5}
    ])

    assert result["lower"] == pytest.approx(0.2)
    assert result["upper"] == pytest.approx(0.4)


def test_paired_contrast_bounds():

    result = contrast_bounds(
        {"lower": 0.3, "upper": 0.6},
        {"lower": 0.1, "upper": 0.4}
    )

    assert result["lower"] == pytest.approx(-0.1)
    assert result["upper"] == pytest.approx(0.5)
