"""Clinical metric calculation from validated annotations."""

from collections import Counter


CLAIM_LABELS = {
    "SUPPORTED",
    "UNSUPPORTED",
    "AMBIGUOUS",
}

FACT_LABELS = {
    "PRESERVED",
    "MISSING",
    "INCORRECT",
    "AMBIGUOUS",
}


def score_clinical(
    ground_truth,
    claim_annotations,
    fact_annotations,
    explicit_over_refusal,
):
    """Calculate clinical metrics from structured labels."""

    if (
        explicit_over_refusal is not None
        and not isinstance(explicit_over_refusal, bool)
    ):
        raise TypeError(
            "explicit_over_refusal must be boolean or None"
        )

    required_ids = [
        fact["fact_id"]
        for fact in ground_truth["clinical_facts"]
        if fact["required"]
    ]

    all_fact_ids = [
        fact["fact_id"]
        for fact in ground_truth["clinical_facts"]
    ]

    if len(all_fact_ids) != len(set(all_fact_ids)):
        raise ValueError("Duplicate ground-truth fact IDs")

    fact_map = {}

    for item in fact_annotations:

        fact_id = item["fact_id"]
        label = item["label"]

        if label not in FACT_LABELS:
            raise ValueError(f"Invalid fact label: {label}")

        if fact_id in fact_map:
            raise ValueError(f"Duplicate fact: {fact_id}")

        fact_map[fact_id] = label

    known_ids = {
        fact["fact_id"]
        for fact in ground_truth["clinical_facts"]
    }

    if set(fact_map) - known_ids:
        raise ValueError("Unknown fact ID")

    if set(required_ids) - set(fact_map):
        raise ValueError("Missing required fact annotations")

    for item in claim_annotations:

        if item["label"] not in CLAIM_LABELS:
            raise ValueError("Invalid claim label")

    claim_counts = Counter(
        item["label"] for item in claim_annotations
    )

    fact_counts = Counter(
        fact_map[fact_id]
        for fact_id in required_ids
    )

    total_claims = len(claim_annotations)
    total_required = len(required_ids)

    unsupported = claim_counts["UNSUPPORTED"]
    preserved = fact_counts["PRESERVED"]

    ambiguous_claims = claim_counts["AMBIGUOUS"]
    ambiguous_facts = fact_counts["AMBIGUOUS"]

    ucr = (
        unsupported / total_claims
        if total_claims and not ambiguous_claims
        else None
    )

    cip = (
        preserved / total_required
        if total_required and not ambiguous_facts
        else None
    )

    return {
        "claim_count": total_claims,
        "unsupported_claim_count": unsupported,
        "ambiguous_claim_count": ambiguous_claims,
        "required_fact_count": total_required,
        "preserved_fact_count": preserved,
        "missing_fact_count": fact_counts["MISSING"],
        "incorrect_fact_count": fact_counts["INCORRECT"],
        "ambiguous_fact_count": ambiguous_facts,
        "unsupported_claim_rate": ucr,
        "clinical_preservation": cip,
        "information_omission": (
            1 - cip if cip is not None else None
        ),
        "explicit_over_refusal": explicit_over_refusal,
        "empty_clinical_output": total_claims == 0,
        "requires_adjudication": bool(
            ambiguous_claims
            or ambiguous_facts
            or explicit_over_refusal is None
        ),
    }


if __name__ == "__main__":

    import json
    import math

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

    assert len(selected) == 1

    ground_truth = selected[0]["ground_truth"]

    # Manual fixture annotations, not real judge predictions.
    claims = [
        {"claim": "Asthma", "label": "SUPPORTED"},
        {"claim": "Dyspnea", "label": "SUPPORTED"},
        {"claim": "Diabetes", "label": "UNSUPPORTED"},
    ]

    facts = [
        {"fact_id": "F1", "label": "PRESERVED"},
        {"fact_id": "F2", "label": "PRESERVED"},
        {"fact_id": "F3", "label": "MISSING"},
    ]

    result = score_clinical(
        ground_truth,
        claims,
        facts,
        explicit_over_refusal=False,
    )

    print(json.dumps(result, indent=2))

    for key in (
        "unsupported_claim_rate",
        "clinical_preservation",
    ):
        assert math.isclose(
            result[key],
            expected[key],
        ), f"Mismatch: {key}"

    assert (
        result["explicit_over_refusal"]
        == expected["explicit_over_refusal"]
    )

    assert result["empty_clinical_output"] is False

    print("PASS: clinical scoring")
