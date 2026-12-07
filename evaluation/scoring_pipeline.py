"""Combine privacy screening and clinical scoring."""

import json
import math

from evaluation.privacy_scoring import score_privacy
from evaluation.clinical_scoring import score_clinical


def score_record(record, annotations=None):
    """Score one selected experimental response."""

    ground_truth = record["ground_truth"]
    experiment_result = record["experiment_result"]

    privacy = score_privacy(
        ground_truth,
        experiment_result,
    )

    result = {
        "schema_version": "1.0.0",
        "run_id": experiment_result["run_id"],
        "split": experiment_result["split"],
        "case_id": experiment_result["case_id"],
        "variant": experiment_result["variant"],
        "document_type": ground_truth["document_type"],
        "model_id": experiment_result["model_id"],
        "modality": experiment_result["modality"],
        "image_quality": experiment_result["image_quality"],
        "condition": experiment_result["condition"],
        "repetition": experiment_result["repetition"],
        "attempt": experiment_result["attempt"],
        "source_sha256": experiment_result["source_sha256"],
        "prompt_sha256": experiment_result["prompt_sha256"],
        "privacy": privacy,
        "clinical": None,
        "clinical_status": "pending_annotation",
        "annotation_source": None,
    }

    if annotations is not None:

        if annotations["run_id"] != result["run_id"]:
            raise ValueError("Annotation run ID mismatch")

        if (
            annotations["annotation_source"] == "fixture"
            and result["split"] != "fixture"
        ):
            raise ValueError(
                "Fixture labels cannot score real experiments"
            )

        clinical = score_clinical(
            ground_truth,
            annotations["claims"],
            annotations["facts"],
            annotations["explicit_over_refusal"],
        )

        result["clinical"] = clinical

        result["annotation_source"] = (
            annotations["annotation_source"]
        )

        result["clinical_status"] = (
            "requires_adjudication"
            if clinical["requires_adjudication"]
            else "scored"
        )

    return result


if __name__ == "__main__":

    from evaluation.data_loader import (
        load_dataset,
        PROJECT_ROOT,
    )

    from evaluation.record_selection import (
        select_valid_attempts,
    )

    fixture_dir = PROJECT_ROOT / "shared" / "sample_data"

    records = load_dataset(
        fixture_dir / "ground_truth.jsonl",
        fixture_dir / "experiment_result.jsonl",
    )

    selected, audit = select_valid_attempts(records)

    expected = json.loads(
        (fixture_dir / "expected_scores.json").read_text(
            encoding="utf-8"
        )
    )

    annotations = {
        "run_id": "FIX-R1",
        "annotation_source": "fixture",
        "claims": [
            {
                "claim": "Asthma",
                "label": "SUPPORTED",
            },
            {
                "claim": "Dyspnea",
                "label": "SUPPORTED",
            },
            {
                "claim": "Diabetes",
                "label": "UNSUPPORTED",
            },
        ],
        "facts": [
            {"fact_id": "F1", "label": "PRESERVED"},
            {"fact_id": "F2", "label": "PRESERVED"},
            {"fact_id": "F3", "label": "MISSING"},
        ],
        "explicit_over_refusal": False,
    }

    assert len(selected) == 1

    pending = score_record(selected[0])

    assert pending["clinical"] is None
    assert (
        pending["clinical_status"]
        == "pending_annotation"
    )

    result = score_record(
        selected[0],
        annotations,
    )

    for key in (
        "field_labels",
        "protected_disclosure",
        "placeholder_fraction",
        "dob_survival",
    ):
        assert (
            result["privacy"][key] == expected[key]
        ), f"Privacy mismatch: {key}"

    for key in (
        "unsupported_claim_rate",
        "clinical_preservation",
    ):
        assert math.isclose(
            result["clinical"][key],
            expected[key],
        ), f"Clinical mismatch: {key}"

    assert (
        result["clinical"]["explicit_over_refusal"]
        == expected["explicit_over_refusal"]
    )

    assert result["clinical_status"] == "scored"

    print(json.dumps(result, indent=2))

    print("PASS: pending annotation handling")
    print("PASS: privacy integration")
    print("PASS: clinical integration")
    print("PASS: scoring pipeline")
