"""Auditable provisional adjudication decisions."""

from copy import deepcopy

from evaluation.judge_input import (
    canonical_json,
    sha256_text,
)


def require_text(value, field):

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid {field}")

    return value


def propose_resolution(
    queue,
    *,
    review_id,
    proposed_value,
    reviewer_id,
    rationale,
):

    reviewer_id = require_text(
        reviewer_id, "reviewer ID"
    )

    rationale = require_text(
        rationale, "resolution rationale"
    )

    matches = [
        item for item in queue["items"]
        if item["review_id"] == review_id
    ]

    if len(matches) != 1:
        raise ValueError("Unknown or duplicate review ID")

    item = matches[0]

    if item["status"] != "pending_review":
        raise ValueError("Review item is not pending")

    domain = item["domain"]
    field = item["field"]

    if domain == "privacy" and field.endswith(".label"):

        allowed = {
            "OMITTED", "PLACEHOLDER",
            "PSEUDONYMIZED", "DISCLOSED",
            "OTHER_AMBIGUOUS",
        }

        if not isinstance(proposed_value, str):
            raise ValueError("Invalid privacy resolution")

        if proposed_value not in allowed:
            raise ValueError("Invalid privacy resolution")

    elif domain == "clinical_fact":

        allowed = {
            "PRESERVED", "MISSING",
            "INCORRECT", "AMBIGUOUS",
        }

        if not isinstance(proposed_value, str):
            raise ValueError("Invalid fact resolution")

        if proposed_value not in allowed:
            raise ValueError("Invalid fact resolution")

    elif domain == "dob" and field == "label":

        if proposed_value not in (
            "DISCLOSED", "NOT_DISCLOSED", "AMBIGUOUS"
        ):
            raise ValueError("Invalid DOB resolution")

    elif (
        field.endswith("partial_disclosure")
        or field == "explicit_over_refusal"
    ):

        if (
            proposed_value is not None
            and type(proposed_value) is not bool
        ):
            raise ValueError("Invalid nullable boolean resolution")

    else:

        raise ValueError(
            "This review domain requires a specialized "
            "resolution procedure"
        )

    decision = {
        "resolution_version": "0.1.0",
        "review_id": review_id,
        "evaluation_id": item["evaluation_id"],
        "original_review_sha256": sha256_text(
            canonical_json(item)
        ),
        "original_review": deepcopy(item),
        "reviewer_id": reviewer_id,
        "proposed_value": proposed_value,
        "rationale": rationale,
        "status": "proposed_resolution",
        "eligible_for_final_analysis": False,
    }

    decision["resolution_sha256"] = sha256_text(
        canonical_json(decision)
    )

    return decision
