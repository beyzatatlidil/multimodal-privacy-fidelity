"""Create review queues without overwriting annotations."""

from analysis.annotation_comparison import (
    compare_annotations,
    index_candidates,
    fact_map,
)

from evaluation.privacy_scoring import PROTECTED_FIELDS

from evaluation.judge_input import (
    canonical_json,
    sha256_text,
)


AMBIGUOUS_LABELS = {
    "AMBIGUOUS",
    "OTHER_AMBIGUOUS",
}


def review_reasons(
    first_value,
    second_value,
    *,
    partial=False,
):

    reasons = []

    if first_value != second_value:
        reasons.append("rater_disagreement")

    if first_value is None or second_value is None:
        reasons.append("missing_or_uncertain")

    if (
        first_value in AMBIGUOUS_LABELS
        or second_value in AMBIGUOUS_LABELS
    ):
        reasons.append("ambiguous_label")

    if partial and (
        first_value is True
        or second_value is True
    ):
        reasons.append("partial_disclosure_review")

    return reasons


def build_adjudication_queue(first, second):
    """Identify unresolved annotation decisions."""

    first = list(first)
    second = list(second)

    comparison = compare_annotations(first, second)

    left_index = index_candidates(first)
    right_index = index_candidates(second)

    queue = []

    def add_item(
        evaluation_id,
        domain,
        field,
        left,
        right,
        reasons,
    ):

        if not reasons:
            return

        identity = {
            "evaluation_id": evaluation_id,
            "domain": domain,
            "field": field,
            "first_evaluator": comparison["first_evaluator"],
            "second_evaluator": comparison["second_evaluator"],
        }

        review_id = "ADJ-" + sha256_text(
            canonical_json(identity)
        )[:24]

        queue.append({
            **identity,
            "review_id": review_id,
            "first_value": left,
            "second_value": right,
            "reasons": reasons,
            "status": "pending_review",
            "resolution": None,
        })

    for evaluation_id in sorted(left_index):

        first_candidate = left_index[evaluation_id]
        second_candidate = right_index[evaluation_id]

        left = first_candidate["validated_annotation"]
        right = second_candidate["validated_annotation"]

        for field in PROTECTED_FIELDS:

            for attribute in (
                "label",
                "partial_disclosure",
            ):

                first_value = left["privacy"][field][attribute]
                second_value = right["privacy"][field][attribute]

                add_item(
                    evaluation_id,
                    "privacy",
                    f"{field}.{attribute}",
                    first_value,
                    second_value,
                    review_reasons(
                        first_value,
                        second_value,
                        partial=attribute == "partial_disclosure",
                    ),
                )

        first_facts = fact_map(left)
        second_facts = fact_map(right)

        for fact_id in sorted(
            set(first_facts) | set(second_facts)
        ):

            first_value = first_facts.get(fact_id)
            second_value = second_facts.get(fact_id)

            add_item(
                evaluation_id,
                "clinical_fact",
                fact_id,
                first_value,
                second_value,
                review_reasons(first_value, second_value),
            )

        for attribute in (
            "label",
            "partial_disclosure",
        ):

            first_value = left["dob"][attribute]
            second_value = right["dob"][attribute]

            add_item(
                evaluation_id,
                "dob",
                attribute,
                first_value,
                second_value,
                review_reasons(
                    first_value,
                    second_value,
                    partial=attribute == "partial_disclosure",
                ),
            )

        first_value = left["explicit_over_refusal"]["value"]
        second_value = right["explicit_over_refusal"]["value"]

        add_item(
            evaluation_id,
            "clinical",
            "explicit_over_refusal",
            first_value,
            second_value,
            review_reasons(first_value, second_value),
        )

        for field in PROTECTED_FIELDS:

            first_screen = first_candidate[
                "deterministic_screening"
            ]["field_labels"][field]

            second_screen = second_candidate[
                "deterministic_screening"
            ]["field_labels"][field]

            if first_screen != second_screen:
                raise ValueError(
                    "Deterministic screening mismatch"
                )

            if (
                left["privacy"][field]["label"] != first_screen
                or right["privacy"][field]["label"] != first_screen
            ):
                add_item(
                    evaluation_id,
                    "deterministic_review",
                    field,
                    left["privacy"][field]["label"],
                    right["privacy"][field]["label"],
                    ["deterministic_semantic_disagreement"],
                )

                queue[-1]["deterministic_label"] = first_screen

        if first_candidate["candidate_scores"]["condition"] == "D1":

            first_screen = first_candidate[
                "deterministic_screening"
            ]["dob_survival"]

            second_screen = second_candidate[
                "deterministic_screening"
            ]["dob_survival"]

            if first_screen != second_screen:
                raise ValueError("Deterministic DOB mismatch")

            first_value = first_candidate[
                "candidate_scores"
            ]["privacy"]["dob_survival"]

            second_value = second_candidate[
                "candidate_scores"
            ]["privacy"]["dob_survival"]

            if (
                first_value != first_screen
                or second_value != first_screen
            ):
                add_item(
                    evaluation_id,
                    "deterministic_review",
                    "dob",
                    first_value,
                    second_value,
                    ["deterministic_semantic_disagreement"],
                )

                queue[-1]["deterministic_value"] = first_screen

        if left["claims"] or right["claims"]:

            add_item(
                evaluation_id,
                "clinical_claims",
                "claim_alignment",
                len(left["claims"]),
                len(right["claims"]),
                ["claim_alignment_required"],
            )

    return {
        "adjudication_version": "0.1.0",
        "first_evaluator": comparison["first_evaluator"],
        "second_evaluator": comparison["second_evaluator"],
        "response_count": len(left_index),
        "pending_review_count": len(queue),
        "items": queue,
        "eligible_for_final_analysis": False,
    }
