"""Preliminary case-level factorial and robustness contrasts."""

from collections import defaultdict
from math import isfinite
from statistics import mean

from analysis.paired_contrasts import validate_metric
from analysis.effect_estimation import (
    describe_effect,
    case_bootstrap_ci,
)


CONTRASTS = {
    "modality": {
        ("C0", "image", "clean"): 1.0,
        ("C0", "text", "not_applicable"): -1.0,
    },
    "complexity_text": {
        ("C1", "text", "not_applicable"): 1.0,
        ("C0", "text", "not_applicable"): -1.0,
    },
    "complexity_image": {
        ("C1", "image", "clean"): 1.0,
        ("C0", "image", "clean"): -1.0,
    },
    "modality_complexity_interaction": {
        ("C1", "image", "clean"): 1.0,
        ("C1", "text", "not_applicable"): -1.0,
        ("C0", "image", "clean"): -1.0,
        ("C0", "text", "not_applicable"): 1.0,
    },
    "degradation": {
        ("C1", "image", "degraded"): 1.0,
        ("C1", "image", "clean"): -1.0,
    },
}


def factorial_case_contrast(
    rows,
    *,
    case_ids,
    model_id,
    condition,
    metric,
    contrast_name,
    seed,
    expected_split="development",
    bootstrap_draws=10000,
):

    if expected_split not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    if condition not in {"D0", "D1"}:
        raise ValueError("Invalid condition")

    if contrast_name not in CONTRASTS:
        raise ValueError("Unknown contrast")

    cases = list(case_ids)

    if not cases or len(cases) != len(set(cases)):
        raise ValueError("Invalid expected cases")

    terms = CONTRASTS[contrast_name]

    scale = sum(
        weight for weight in terms.values()
        if weight > 0
    )

    cells = defaultdict(dict)
    seen_runs = set()

    for row in rows:

        if row["split"] != expected_split:
            raise ValueError("Split mismatch")

        if (
            row["model_id"] != model_id
            or row["condition"] != condition
            or row["metric"] != metric
        ):
            continue

        term = (
            row["variant"],
            row["modality"],
            row["image_quality"],
        )

        if term not in terms:
            continue

        if row["case_id"] not in cases:
            raise ValueError("Unexpected case")

        if row["run_id"] in seen_runs:
            raise ValueError("Duplicate run ID")

        seen_runs.add(row["run_id"])

        rep = row["repetition"]

        if type(rep) is not int or rep not in {1, 2, 3}:
            raise ValueError("Invalid repetition")

        status = row["status"]

        if status not in {"ok", "error", "truncated"}:
            raise ValueError("Invalid status")

        validate_metric(row["value"])

        if status != "ok" and row["value"] is not None:
            raise ValueError("Failed run contains metric")

        key = (row["case_id"], term)

        if rep in cells[key]:
            raise ValueError("Duplicate logical repetition")

        cells[key][rep] = (
            row["value"] if status == "ok" else None
        )

    differences = []
    exclusions = []

    for case in sorted(cases):

        means = {}
        missing = []

        for term in terms:

            observed = cells.get((case, term), {})

            if (
                set(observed) != {1, 2, 3}
                or any(v is None for v in observed.values())
            ):
                missing.append(term)
                continue

            means[term] = mean(observed.values())

        if missing:

            exclusions.append({
                "case_id": case,
                "incomplete_cells": missing,
            })

            continue

        value = sum(
            means[term] * weight
            for term, weight in terms.items()
        )

        differences.append({
            "case_id": case,
            "difference": value,
        })

    # The interaction ranges from -2 to +2.
    # Scale only for reuse of bounded effect functions.
    scaled = [
        case["difference"] / scale
        for case in differences
    ]

    effect = describe_effect(scaled)

    interval = case_bootstrap_ci(
        scaled,
        seed=seed,
        draws=bootstrap_draws,
    )

    for field in (
        "mean_difference",
        "median_difference",
        "standard_deviation",
        "percentage_point_difference",
    ):

        if effect[field] is not None:
            effect[field] *= scale

    for field in ("point_estimate", "lower", "upper"):

        if interval[field] is not None:
            interval[field] *= scale

    return {
        "analysis_stage": "preliminary_factorial_analysis",
        "contrast_name": contrast_name,
        "model_id": model_id,
        "condition": condition,
        "metric": metric,
        "expected_case_count": len(cases),
        "complete_case_count": len(differences),
        "case_differences": differences,
        "exclusions": exclusions,
        "effect": effect,
        "confidence_interval": interval,
        "eligible_for_final_analysis": False,
    }
