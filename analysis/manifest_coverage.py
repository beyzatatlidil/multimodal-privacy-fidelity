"""Independent core experiment coverage validation."""

from collections import defaultdict
from itertools import product

from evaluation.record_selection import (
    logical_key,
    select_valid_attempts,
)


def expected_core_keys(
    case_ids,
    model_ids,
    *,
    split="development",
    variants=("C0", "C1"),
):

    if split not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    cases = tuple(case_ids)
    models = tuple(model_ids)
    variants = tuple(variants)

    if not cases or len(cases) != len(set(cases)):
        raise ValueError("Invalid expected cases")

    if len(models) != 2 or len(set(models)) != 2:
        raise ValueError("Two distinct models required")

    if (
        not variants
        or len(variants) != len(set(variants))
        or set(variants) - {"C0", "C1"}
    ):
        raise ValueError("Invalid variants")

    keys = set()

    for case, variant, model, modality in product(
        cases,
        variants,
        models,
        ("text", "image"),
    ):

        quality = (
            "clean" if modality == "image"
            else "not_applicable"
        )

        prefix = (
            split,
            case,
            variant,
            model,
            modality,
            quality,
        )

        keys.add(prefix + ("READING", 1))

        for condition, repetition in product(
            ("D0", "D1"),
            (1, 2, 3),
        ):

            keys.add(
                prefix + (condition, repetition)
            )

    return keys


def audit_manifest_coverage(records, expected_keys):

    records = list(records)

    expected = set(expected_keys)

    if not expected:
        raise ValueError("Empty expected manifest")

    observed = defaultdict(list)
    seen = set()

    for record in records:

        experiment = record["experiment_result"]

        run_id = experiment["run_id"]

        if run_id in seen:
            raise ValueError("Duplicate run ID")

        seen.add(run_id)

        observed[
            logical_key(experiment)
        ].append(record)

    selected, audit = select_valid_attempts(records)

    successful = {
        logical_key(r["experiment_result"])
        for r in selected
    }

    observed_keys = set(observed)

    unexpected = observed_keys - expected

    missing = expected - observed_keys

    unsuccessful = (
        expected & observed_keys
    ) - successful

    completed = expected & successful

    groups = {}

    for condition in ("D0", "D1", "READING"):

        planned = {
            key for key in expected
            if key[6] == condition
        }

        groups[condition] = {
            "expected": len(planned),
            "successful": len(planned & completed),
            "missing": len(planned & missing),
            "unsuccessful": len(planned & unsuccessful),
        }

    return {
        "analysis_stage": "preliminary_manifest_audit",
        "expected_count": len(expected),
        "attempt_count": len(records),
        "completed_count": len(completed),
        "missing_count": len(missing),
        "unsuccessful_count": len(unsuccessful),
        "unexpected_count": len(unexpected),
        "coverage_fraction": len(completed) / len(expected),
        "complete": not (
            missing or unsuccessful or unexpected
        ),
        "groups": groups,
        "missing_keys": sorted(missing),
        "unsuccessful_keys": sorted(unsuccessful),
        "unexpected_keys": sorted(unexpected),
        "selection_audit": audit,
        "eligible_for_final_analysis": False,
    }
