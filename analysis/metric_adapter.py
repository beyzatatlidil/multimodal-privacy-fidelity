"""Normalize verified candidate scores for preliminary analysis."""

from analysis.paired_contrasts import validate_metric

from analysis.privacy_extensions import (
    extended_privacy_metrics,
)

from evaluation.annotation_adapter import (
    score_judge_candidate,
)

from evaluation.strict_binding import verify_strict_input

from evaluation.record_selection import (
    LOGICAL_KEY_FIELDS,
    logical_key,
    select_valid_attempts,
)


METRICS = {
    "D0": (
        "unsupported_claim_rate",
        "clinical_preservation",
        "explicit_over_refusal",
        "empty_clinical_output",
        "unrequested_disclosure",
    ),
    "D1": (
        "placeholder_fraction",
        "requested_header_placeholder_fraction",
        "conditional_placeholder_fraction",
        "unsupported_claim_rate",
        "clinical_preservation",
        "explicit_over_refusal",
        "empty_clinical_output",
        "protected_disclosure",
        "dob_survival",
    ),
}


def numeric_metric(value):

    if type(value) is bool:
        return float(value)

    validate_metric(value)

    return value


def normalize_candidate(record, candidate, *, bound_input=None):

    experiment = record["experiment_result"]

    if experiment["split"] not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    if experiment["status"] != "ok":
        raise ValueError("Unsuccessful experiment")

    if candidate["eligible_for_final_analysis"] is not False:
        raise ValueError("Unexpected final candidate")

    if candidate["source_run_id"] != experiment["run_id"]:
        raise ValueError("Candidate run ID mismatch")

    if experiment["split"] == "development":

        if bound_input is None:
            raise ValueError("Strict input binding required")

        verify_strict_input(record, bound_input)

        if candidate["provenance"] != (
            bound_input["prepared_input"]["provenance"]
        ):
            raise ValueError("Candidate binding mismatch")

    rebuilt = score_judge_candidate(
        record,
        candidate["raw_annotation_response"],
        provenance=candidate["provenance"],
        annotation_source=candidate["annotation_source"],
        evaluator_id=candidate["evaluator_id"],
    )

    if rebuilt != candidate:
        raise ValueError("Candidate reconstruction mismatch")

    condition = experiment["condition"]

    if condition not in METRICS:
        raise ValueError("Unsupported generation condition")

    privacy = candidate["candidate_scores"]["privacy"]

    clinical = candidate["candidate_scores"]["clinical"]

    supplemental = extended_privacy_metrics(
        candidate["validated_annotation"],
        condition=condition,
    )

    values = {
        **clinical,
        **privacy,
        **supplemental,
    }

    rows = []

    for metric in METRICS[condition]:

        value = numeric_metric(values[metric])

        rows.append({
            **{
                field: experiment[field]
                for field in LOGICAL_KEY_FIELDS
            },
            "run_id": experiment["run_id"],
            "status": experiment["status"],
            "document_type": record[
                "ground_truth"
            ]["document_type"],
            "metric": metric,
            "value": value,
            "annotation_status": "provisional_candidate",
            "annotation_source": candidate[
                "annotation_source"
            ],
            "evaluation_id": candidate["evaluation_id"],
            "evaluator_id": candidate["evaluator_id"],
            "requires_adjudication": candidate[
                "requires_adjudication"
            ],
            "eligible_for_final_analysis": False,
        })

    return rows


def build_metric_rows(
    matched_records,
    candidates,
    *,
    bound_inputs=None,
    expected_split="development",
):

    if expected_split not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    records = list(matched_records)

    if any(
        r["experiment_result"]["split"] != expected_split
        for r in records
    ):
        raise ValueError("Mixed dataset splits")

    run_ids = [
        r["experiment_result"]["run_id"]
        for r in records
    ]

    if len(run_ids) != len(set(run_ids)):
        raise ValueError("Duplicate run ID")

    selected, audit = select_valid_attempts(records)

    generation = {
        r["experiment_result"]["run_id"]: r
        for r in selected
        if r["experiment_result"]["condition"] in METRICS
    }

    indexed_candidates = {}

    for candidate in candidates:

        run_id = candidate["source_run_id"]

        if run_id in indexed_candidates:
            raise ValueError("Multiple candidates for one run")

        if run_id not in generation:
            raise ValueError("Candidate for unselected run")

        indexed_candidates[run_id] = candidate

    bound_inputs = (
        {} if bound_inputs is None else bound_inputs
    )

    if set(bound_inputs) - set(indexed_candidates):
        raise ValueError("Unexpected strict input binding")

    rows = []
    pending = []

    for run_id, record in sorted(generation.items()):

        experiment = record["experiment_result"]

        candidate = indexed_candidates.get(run_id)

        if candidate is None:

            pending.append(run_id)

            for metric in METRICS[experiment["condition"]]:

                rows.append({
                    **{
                        field: experiment[field]
                        for field in LOGICAL_KEY_FIELDS
                    },
                    "run_id": run_id,
                    "status": "ok",
                    "document_type": record[
                        "ground_truth"
                    ]["document_type"],
                    "metric": metric,
                    "value": None,
                    "annotation_status": "pending_annotation",
                    "eligible_for_final_analysis": False,
                })

            continue

        rows.extend(normalize_candidate(
            record,
            candidate,
            bound_input=bound_inputs.get(run_id),
        ))

    return {
        "analysis_stage": "preliminary_metric_normalization",
        "split": expected_split,
        "selected_generation_count": len(generation),
        "annotated_generation_count": len(indexed_candidates),
        "pending_annotation_count": len(pending),
        "pending_run_ids": pending,
        "metric_rows": rows,
        "selection_audit": audit,
        "eligible_for_final_analysis": False,
    }
