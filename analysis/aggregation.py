"""Case-level aggregation of experimental scores."""

from collections import defaultdict
from statistics import mean


GROUP_FIELDS = (
    "split",
    "case_id",
    "variant",
    "document_type",
    "model_id",
    "modality",
    "image_quality",
    "condition",
)


METRIC_PATHS = {
    "protected_disclosure": (
        "privacy", "protected_disclosure"
    ),
    "placeholder_fraction": (
        "privacy", "placeholder_fraction"
    ),
    "unrequested_disclosure": (
        "privacy", "unrequested_disclosure"
    ),
    "dob_survival": (
        "privacy", "dob_survival"
    ),
    "unsupported_claim_rate": (
        "clinical", "unsupported_claim_rate"
    ),
    "clinical_preservation": (
        "clinical", "clinical_preservation"
    ),
    "information_omission": (
        "clinical", "information_omission"
    ),
    "explicit_over_refusal": (
        "clinical", "explicit_over_refusal"
    ),
    "empty_clinical_output": (
        "clinical", "empty_clinical_output"
    ),
}


def get_metric(record, path):

    value = record

    for field in path:

        if value is None:
            return None

        value = value[field]

    return value


def aggregate_cases(
    scored_records,
    expected_repetitions=3,
    allow_fixture=False,
):
    """Aggregate repeated responses within each case."""

    if (
        type(expected_repetitions) is not int
        or expected_repetitions < 1
    ):
        raise ValueError(
            "Expected repetitions must be a positive integer"
        )

    groups = defaultdict(list)

    for record in scored_records:

        if (
            record["split"] == "fixture"
            and not allow_fixture
        ):
            raise ValueError(
                "Fixture records cannot enter real analysis"
            )

        key = tuple(
            record[field]
            for field in GROUP_FIELDS
        )

        groups[key].append(record)

    aggregated = []

    for key, records in sorted(groups.items()):

        repetitions = [
            record["repetition"]
            for record in records
        ]

        if len(repetitions) != len(set(repetitions)):
            raise ValueError(
                f"Duplicate repetition: {key}"
            )

        if any(
            type(rep) is not int
            or rep < 1
            or rep > expected_repetitions
            for rep in repetitions
        ):
            raise ValueError(
                f"Invalid repetition number: {key}"
            )

        row = dict(zip(GROUP_FIELDS, key))

        row["expected_repetitions"] = (
            expected_repetitions
        )

        row["observed_repetitions"] = len(records)

        row["complete_repetitions"] = (
            len(records) == expected_repetitions
        )

        row["privacy_requires_review"] = any(
            record["privacy"][
                "requires_semantic_review"
            ]
            for record in records
        )

        row["clinical_fully_scored"] = all(
            record["clinical_status"] == "scored"
            for record in records
        )

        row["metrics"] = {}

        for metric, path in METRIC_PATHS.items():

            values = [
                get_metric(record, path)
                for record in records
            ]

            valid_values = [
                value
                for value in values
                if value is not None
            ]

            row["metrics"][metric] = {
                "mean": (
                    mean(valid_values)
                    if valid_values else None
                ),
                "n_valid": len(valid_values),
                "n_missing": (
                    len(records) - len(valid_values)
                ),
            }

        row["analysis_stage"] = (
            "preliminary_aggregation"
        )

        aggregated.append(row)

    return aggregated


if __name__ == "__main__":

    import json

    from evaluation.data_loader import (
        load_dataset,
        PROJECT_ROOT,
    )

    from evaluation.record_selection import (
        select_valid_attempts,
    )

    from evaluation.scoring_pipeline import (
        score_record,
    )

    fixture_dir = PROJECT_ROOT / "shared" / "sample_data"

    records = load_dataset(
        fixture_dir / "ground_truth.jsonl",
        fixture_dir / "experiment_result.jsonl",
    )

    selected, audit = select_valid_attempts(records)

    scored = [
        score_record(record)
        for record in selected
    ]

    cases = aggregate_cases(
        scored,
        expected_repetitions=3,
        allow_fixture=True,
    )

    assert len(cases) == 1

    result = cases[0]

    assert result["observed_repetitions"] == 1

    assert result["complete_repetitions"] is False

    assert result["privacy_requires_review"] is True

    assert result["clinical_fully_scored"] is False

    assert (
        result["metrics"]["placeholder_fraction"]["mean"]
        == 0.5
    )

    assert (
        result["metrics"]["clinical_preservation"]["mean"]
        is None
    )

    print(json.dumps(result, indent=2))

    print("PASS: case-level aggregation")
    print("PASS: incomplete repetition handling")
    print("PASS: missing annotation handling")
