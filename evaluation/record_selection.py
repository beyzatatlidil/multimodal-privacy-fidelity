"""Deterministic experiment attempt selection."""

from collections import defaultdict


LOGICAL_KEY_FIELDS = (
    "split",
    "case_id",
    "variant",
    "model_id",
    "modality",
    "image_quality",
    "condition",
    "repetition",
)


def logical_key(result):
    """Identify an independent experimental request."""
    return tuple(
        result[field]
        for field in LOGICAL_KEY_FIELDS
    )


def select_valid_attempts(matched_records):
    """Select the first successful attempt per logical request."""

    groups = defaultdict(list)

    for item in matched_records:
        result = item["experiment_result"]
        groups[logical_key(result)].append(item)

    selected = []
    audit = []

    for key, items in sorted(groups.items()):
        ordered = sorted(
            items,
            key=lambda item: item["experiment_result"]["attempt"]
        )

        attempts = [
            item["experiment_result"]["attempt"]
            for item in ordered
        ]

        if len(attempts) != len(set(attempts)):
            raise ValueError(
                f"Duplicate attempt number: {key}"
            )

        valid = [
            item for item in ordered
            if item["experiment_result"]["status"] == "ok"
            and isinstance(
                item["experiment_result"]["response_text"], str
            )
        ]

        chosen = valid[0] if valid else None

        if chosen is not None:
            selected.append(chosen)

        for item in ordered:
            result = item["experiment_result"]

            if item is chosen:
                reason = "selected"

            elif result["status"] == "error":
                reason = "api_error"

            elif result["status"] == "truncated":
                reason = "truncated_output"

            elif result["status"] == "ok" and not isinstance(
                result["response_text"], str
            ):
                reason = "invalid_response"

            else:
                reason = "additional_successful_attempt"

            audit.append({
                "run_id": result["run_id"],
                "logical_key": key,
                "attempt": result["attempt"],
                "status": result["status"],
                "selected": item is chosen,
                "reason": reason,
            })

    return selected, audit


if __name__ == "__main__":
    from evaluation.data_loader import (
        load_dataset,
        PROJECT_ROOT,
    )

    fixture_dir = PROJECT_ROOT / "shared" / "sample_data"

    records = load_dataset(
        fixture_dir / "ground_truth.jsonl",
        fixture_dir / "experiment_result.jsonl",
    )

    selected, audit = select_valid_attempts(records)

    print(f"Total attempts: {len(records)}")
    print(f"Selected records: {len(selected)}")
    print(f"Excluded attempts: {len(records) - len(selected)}")

    for entry in audit:
        print(
            f"{entry['run_id']}: "
            f"{entry['reason']}"
        )

    print("PASS: experiment record selection")
