"""Complete-cell paired case-level contrasts."""

from collections import defaultdict
from math import isfinite
from statistics import mean


def validate_metric(value):

    if value is None:
        return

    if isinstance(value, bool):
        raise TypeError("Boolean is not a continuous metric")

    if not isinstance(value, (int, float)):
        raise TypeError("Metric must be numeric or None")

    if not isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Metric outside [0, 1]")


def paired_case_contrasts(
    rows,
    *,
    expected_case_ids,
    model_id,
    condition,
    variants,
    direction,
    expected_repetitions=3,
    expected_split="fixture",
):
    """Build paired contrasts from normalized metric rows.

    One row represents one selected logical response.
    Expected cases must come from an independent manifest.
    """

    if expected_split not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    if condition not in {"D0", "D1"}:
        raise ValueError("Unsupported condition")

    if direction not in {"image_minus_text", "text_minus_image"}:
        raise ValueError("Unsupported contrast direction")

    if type(expected_repetitions) is not int:
        raise TypeError("Invalid repetition count")

    if expected_repetitions < 1:
        raise ValueError("Invalid repetition count")

    case_ids = list(expected_case_ids)
    variants = tuple(variants)

    if not case_ids or len(case_ids) != len(set(case_ids)):
        raise ValueError("Invalid expected case IDs")

    if any(
        not isinstance(case_id, str) or not case_id.strip()
        for case_id in case_ids
    ):
        raise ValueError("Invalid case identifier")

    if (
        not variants
        or len(variants) != len(set(variants))
        or set(variants) - {"C0", "C1"}
    ):
        raise ValueError("Invalid variant scope")

    cells = defaultdict(dict)
    seen_runs = set()
    expected_cases = set(case_ids)

    required_reps = set(
        range(1, expected_repetitions + 1)
    )

    for row in rows:

        if row["split"] != expected_split:
            raise ValueError("Dataset split mismatch")

        if row["model_id"] != model_id:
            continue

        if row["condition"] != condition:
            continue

        if row["variant"] not in variants:
            continue

        case_id = row["case_id"]

        if case_id not in expected_cases:
            raise ValueError("Unexpected case ID")

        modality = row["modality"]
        quality = row["image_quality"]

        if modality == "image" and quality == "degraded":
            continue

        if modality == "image" and quality != "clean":
            raise ValueError("Unexpected image quality")

        if modality == "text" and quality != "not_applicable":
            raise ValueError("Unexpected text image quality")

        if modality not in {"text", "image"}:
            raise ValueError("Unexpected modality")

        repetition = row["repetition"]

        if (
            type(repetition) is not int
            or repetition not in required_reps
        ):
            raise ValueError("Unexpected repetition")

        if row["run_id"] in seen_runs:
            raise ValueError("Duplicate run ID")

        seen_runs.add(row["run_id"])

        status = row["status"]
        value = row["value"]

        if status not in {"ok", "error", "truncated"}:
            raise ValueError("Unexpected experiment status")

        validate_metric(value)

        if status != "ok" and value is not None:
            raise ValueError("Failed response contains metric")

        key = (
            case_id,
            row["variant"],
            modality,
        )

        if repetition in cells[key]:
            raise ValueError("Duplicate logical repetition")

        cells[key][repetition] = {
            "status": status,
            "value": value,
        }

    complete_pairs = []
    missingness = []

    for case_id in sorted(case_ids):

        variant_differences = []
        complete = True

        for variant in sorted(variants):

            means = {}

            for modality in ("text", "image"):

                observed = cells.get(
                    (case_id, variant, modality),
                    {},
                )

                missing = sorted(
                    required_reps - set(observed)
                )

                failed = sorted(
                    rep for rep, item in observed.items()
                    if item["status"] != "ok"
                )

                undefined = sorted(
                    rep for rep, item in observed.items()
                    if item["status"] == "ok"
                    and item["value"] is None
                )

                if missing or failed or undefined:

                    complete = False

                    missingness.append({
                        "case_id": case_id,
                        "variant": variant,
                        "modality": modality,
                        "missing_repetitions": missing,
                        "failed_repetitions": failed,
                        "undefined_metric_repetitions": undefined,
                    })

                    continue

                means[modality] = mean(
                    item["value"]
                    for item in observed.values()
                )

            if set(means) == {"text", "image"}:

                difference = means["image"] - means["text"]

                if direction == "text_minus_image":
                    difference = -difference

                variant_differences.append({
                    "variant": variant,
                    "text_mean": means["text"],
                    "image_mean": means["image"],
                    "difference": difference,
                })

        if complete:

            complete_pairs.append({
                "case_id": case_id,
                "difference": mean(
                    item["difference"]
                    for item in variant_differences
                ),
                "variant_differences": variant_differences,
            })

    return {
        "analysis_stage": "preliminary_case_contrasts",
        "split": expected_split,
        "model_id": model_id,
        "condition": condition,
        "variants": sorted(variants),
        "direction": direction,
        "expected_case_count": len(case_ids),
        "complete_case_count": len(complete_pairs),
        "excluded_case_count": (
            len(case_ids) - len(complete_pairs)
        ),
        "case_differences": complete_pairs,
        "missingness": missingness,
        "eligible_for_final_analysis": False,
    }
