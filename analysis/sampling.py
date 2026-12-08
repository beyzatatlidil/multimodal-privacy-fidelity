"""Reproducible stratified sampling of selected core responses."""

import hashlib
import json

from collections import defaultdict
from fractions import Fraction
from math import ceil


STRATIFICATION_FIELDS = (
    "model_id",
    "modality",
    "variant",
    "condition",
    "document_type",
)


def stable_rank(seed, namespace, value):
    payload = json.dumps(
        [seed, namespace, value],
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def get_stratum(record):
    experiment = record["experiment_result"]
    ground_truth = record["ground_truth"]

    return (
        experiment["model_id"],
        experiment["modality"],
        experiment["variant"],
        experiment["condition"],
        ground_truth["document_type"],
    )


def stratified_sample(
    records,
    *,
    seed,
    fraction=0.10,
    expected_split="confirmatory",
):
    """Sample already-selected successful core responses.

    Uses proportional allocation with largest remainders.
    Does not inspect response content or outcome scores.
    """

    if type(seed) is not int:
        raise TypeError("Seed must be an integer")

    if isinstance(fraction, bool):
        raise ValueError("Invalid sampling fraction")

    rate = Fraction(str(fraction))

    if not 0 < rate <= 1:
        raise ValueError(
            "Sampling fraction must be in (0, 1]"
        )

    if expected_split not in {
        "fixture", "development", "confirmatory"
    }:
        raise ValueError("Unsupported dataset split")

    records = list(records)

    if not records:
        raise ValueError("No records available")

    groups = defaultdict(list)
    seen_runs = set()
    seen_logical_keys = set()

    for record in records:
        experiment = record["experiment_result"]
        ground_truth = record["ground_truth"]

        if experiment["split"] != expected_split:
            raise ValueError("Unexpected dataset split")

        for field in ("split", "case_id", "variant"):
            if experiment[field] != ground_truth[field]:
                raise ValueError(
                    f"Ground truth mismatch: {field}"
                )

        if experiment["status"] != "ok":
            raise ValueError(
                "Only successful records can be sampled"
            )

        if experiment["condition"] not in {"D0", "D1"}:
            raise ValueError("Non-core condition")

        if experiment["variant"] not in {"C0", "C1"}:
            raise ValueError("Non-core variant")

        modality = experiment["modality"]
        quality = experiment["image_quality"]

        if modality not in {"text", "image"}:
            raise ValueError("Unknown modality")

        if modality == "image" and quality != "clean":
            raise ValueError("Non-core image quality")

        if modality == "text" and quality != "not_applicable":
            raise ValueError("Unexpected text image quality")

        repetition = experiment["repetition"]

        if type(repetition) is not int or repetition not in {
            1, 2, 3
        }:
            raise ValueError("Invalid core repetition")

        run_id = experiment["run_id"]

        if not isinstance(run_id, str) or not run_id.strip():
            raise ValueError("Invalid run ID")

        if run_id in seen_runs:
            raise ValueError("Duplicate run ID")

        seen_runs.add(run_id)

        logical_key = tuple(
            experiment[field]
            for field in (
                "split", "case_id", "variant", "model_id",
                "modality", "image_quality", "condition",
                "repetition",
            )
        )

        if logical_key in seen_logical_keys:
            raise ValueError("Duplicate logical experiment")

        seen_logical_keys.add(logical_key)

        groups[get_stratum(record)].append(record)

    population = len(records)
    target = ceil(population * rate)

    allocation = {}
    remainders = {}

    for stratum, group in groups.items():
        quota = Fraction(target * len(group), population)

        allocation[stratum] = int(quota)
        remainders[stratum] = quota - int(quota)

    remaining = target - sum(allocation.values())

    ranked_strata = sorted(
        groups,
        key=lambda stratum: (
            -remainders[stratum],
            stable_rank(seed, "allocation", stratum),
            stratum,
        ),
    )

    for stratum in ranked_strata[:remaining]:
        allocation[stratum] += 1

    selected = []
    audit = []

    for stratum in sorted(groups):

        group = sorted(
            groups[stratum],
            key=lambda record: (
                stable_rank(
                    seed,
                    "sample",
                    record["experiment_result"]["run_id"],
                ),
                record["experiment_result"]["run_id"],
            ),
        )

        count = allocation[stratum]

        selected.extend(group[:count])

        audit.append({
            "stratum": dict(zip(
                STRATIFICATION_FIELDS, stratum
            )),
            "population": len(group),
            "selected": count,
            "covered": count > 0,
        })

    selected.sort(
        key=lambda record: record[
            "experiment_result"
        ]["run_id"]
    )

    assert len(selected) == target

    return {
        "sampling_version": "0.1.0",
        "sampling_stage": "development_candidate",
        "seed": seed,
        "fraction": float(rate),
        "split": expected_split,
        "population_size": population,
        "sample_size": target,
        "stratification_fields": list(
            STRATIFICATION_FIELDS
        ),
        "strata": audit,
        "uncovered_strata_count": sum(
            not item["covered"] for item in audit
        ),
        "selected_run_ids": [
            record["experiment_result"]["run_id"]
            for record in selected
        ],
        "selected_records": selected,
    }
