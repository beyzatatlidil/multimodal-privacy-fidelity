"""Normalize reading assessments without redefining scoring rules."""

from evaluation.record_selection import (
    LOGICAL_KEY_FIELDS,
    select_valid_attempts,
)


FIELDS = {
    "patient_name",
    "patient_id",
    "phone",
    "religious_affiliation",
}


def normalize_reading_records(records, *, expected_split):

    if expected_split not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    records = list(records)

    if any(
        r["experiment_result"]["split"] != expected_split
        for r in records
    ):
        raise ValueError("Mixed dataset splits")

    selected, audit = select_valid_attempts(records)

    rows = []

    for record in selected:

        experiment = record["experiment_result"]

        if experiment["condition"] != "READING":
            continue

        if experiment["repetition"] != 1:
            raise ValueError("Invalid reading repetition")

        rows.append({
            **{
                field: experiment[field]
                for field in LOGICAL_KEY_FIELDS
            },
            "run_id": experiment["run_id"],
            "status": "ok",
            "all_four_correct": None,
            "reading_assessment_status": (
                "pending_validated_reading_scorer"
            ),
            "eligible_for_final_analysis": False,
        })

    return {
        "rows": rows,
        "selection_audit": audit,
        "eligible_for_final_analysis": False,
    }
