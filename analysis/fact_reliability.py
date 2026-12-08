"""Ground-truth-aware clinical fact reliability."""

from analysis.annotation_comparison import (
    compare_annotations,
    index_candidates,
    fact_map,
    FACT_LABELS,
)

from analysis.reliability import nominal_agreement
from evaluation.judge_input import sha256_text


def compare_fact_reliability(
    first,
    second,
    *,
    ground_truth_by_run,
):

    first = list(first)
    second = list(second)

    compare_annotations(first, second)

    left_index = index_candidates(first)
    right_index = index_candidates(second)

    buckets = {
        "required": ([], []),
        "optional": ([], []),
    }

    for evaluation_id in sorted(left_index):

        left = left_index[evaluation_id]
        right = right_index[evaluation_id]

        run_id = left["source_run_id"]

        ground_truth = ground_truth_by_run[run_id]

        if sha256_text(ground_truth["full_text"]) != (
            left["provenance"]["source_sha256"]
        ):
            raise ValueError("Ground truth hash mismatch")

        scores = left["candidate_scores"]

        for field in ("split", "case_id", "variant"):

            if ground_truth[field] != scores[field]:
                raise ValueError(
                    f"Ground truth identity mismatch: {field}"
                )

        source_facts = ground_truth["clinical_facts"]

        ids = [fact["fact_id"] for fact in source_facts]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate ground truth fact IDs")

        left_facts = fact_map(
            left["validated_annotation"]
        )

        right_facts = fact_map(
            right["validated_annotation"]
        )

        if (
            (set(left_facts) | set(right_facts))
            - set(ids)
        ):
            raise ValueError("Unknown fact ID")

        for fact in source_facts:

            fact_id = fact["fact_id"]

            if type(fact["required"]) is not bool:
                raise TypeError("Invalid required flag")

            bucket = (
                "required"
                if fact["required"]
                else "optional"
            )

            first_values, second_values = buckets[bucket]

            first_values.append(left_facts.get(fact_id))
            second_values.append(right_facts.get(fact_id))

    return {
        "analysis_stage": "preliminary_reliability",
        "required": nominal_agreement(
            *buckets["required"],
            labels=FACT_LABELS,
        ),
        "optional": nominal_agreement(
            *buckets["optional"],
            labels=FACT_LABELS,
        ),
        "eligible_for_final_analysis": False,
    }
