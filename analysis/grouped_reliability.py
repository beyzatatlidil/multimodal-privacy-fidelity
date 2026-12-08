"""Stratum-specific descriptive reliability reports."""

from collections import defaultdict

from analysis.annotation_comparison import (
    compare_annotations,
    index_candidates,
)


ALLOWED_GROUP_FIELDS = {
    "condition",
    "model_id",
    "modality",
    "variant",
    "document_type",
    "image_quality",
}


def grouped_reliability(
    first,
    second,
    *,
    group_fields=("condition",),
):

    first = list(first)
    second = list(second)

    fields = tuple(group_fields)

    if not fields or len(fields) != len(set(fields)):
        raise ValueError("Invalid grouping fields")

    if set(fields) - ALLOWED_GROUP_FIELDS:
        raise ValueError("Unsupported grouping field")

    overall = compare_annotations(first, second)

    first_index = index_candidates(first)
    second_index = index_candidates(second)

    splits = {
        item["candidate_scores"]["split"]
        for item in first + second
    }

    if len(splits) != 1:
        raise ValueError("Mixed dataset splits")

    groups = defaultdict(lambda: ([], []))

    for evaluation_id in sorted(first_index):

        left = first_index[evaluation_id]
        right = second_index[evaluation_id]

        left_key = tuple(
            left["candidate_scores"][field]
            for field in fields
        )

        right_key = tuple(
            right["candidate_scores"][field]
            for field in fields
        )

        if left_key != right_key:
            raise ValueError("Grouping metadata mismatch")

        groups[left_key][0].append(left)
        groups[left_key][1].append(right)

    reports = []

    for key, pair in sorted(groups.items()):

        report = compare_annotations(*pair)

        reports.append({
            "group": dict(zip(fields, key)),
            "report": report,
        })

    return {
        "analysis_stage": "preliminary_reliability",
        "group_fields": list(fields),
        "overall": overall,
        "groups": reports,
        "eligible_for_final_analysis": False,
    }
