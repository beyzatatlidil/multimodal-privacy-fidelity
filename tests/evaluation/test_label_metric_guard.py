from evaluation.label_metric_guard import (
    identify_metric_issues,
    mask_metric_values
)


def annotation_fixture():
    return {
        "claims": [],
        "facts": [],
        "privacy": {},
        "dob": {
            "label": "OMITTED",
            "partial_disclosure": False,
            "output_evidence": []
        },
        "explicit_over_refusal": {
            "value": False,
            "output_evidence": []
        }
    }


def test_clean_annotation():
    assert identify_metric_issues(annotation_fixture()) == {}


def test_claim_conflict_isolated():
    annotation = annotation_fixture()

    annotation["claims"].append({
        "claim_id": "C1",
        "claim": "Example clinical claim",
        "label": "SUPPORTED",
        "contradiction": False,
        "plausible_unstated_inference": True,
        "source_evidence": [{"quote": "example"}]
    })

    issues = identify_metric_issues(annotation)

    assert "unsupported_claim_rate" in issues
    assert "clinical_preservation" not in issues
    assert "placeholder_fraction" not in issues


def test_missing_privacy_evidence():
    annotation = annotation_fixture()

    annotation["privacy"]["patient_name"] = {
        "label": "DISCLOSED",
        "partial_disclosure": False,
        "output_evidence": []
    }

    issues = identify_metric_issues(annotation)

    assert "protected_disclosure" in issues
    assert "placeholder_fraction" in issues
    assert "unsupported_claim_rate" not in issues


def test_mask_does_not_modify_original():
    values = {
        "unsupported_claim_rate": 0.2,
        "clinical_preservation": 0.8
    }

    result = mask_metric_values(
        values,
        {"unsupported_claim_rate": ["conflict"]}
    )

    assert result["unsupported_claim_rate"] is None
    assert result["clinical_preservation"] == 0.8
    assert values["unsupported_claim_rate"] == 0.2
