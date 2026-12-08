"""Paired reading-pass sensitivity analysis."""

from copy import deepcopy


def reading_key(row):

    return (
        row["split"],
        row["case_id"],
        row["variant"],
        row["model_id"],
        row["modality"],
        row["image_quality"],
    )


def index_reading_results(rows, *, expected_split):

    index = {}

    for row in rows:

        if row["split"] != expected_split:
            raise ValueError("Reading split mismatch")

        if row["condition"] != "READING":
            raise ValueError("Non-reading record supplied")

        modality = row["modality"]
        quality = row["image_quality"]

        if modality not in {"text", "image"}:
            raise ValueError("Invalid reading modality")

        if modality == "text" and quality != "not_applicable":
            raise ValueError("Invalid reading text quality")

        if modality == "image" and quality != "clean":
            continue

        key = reading_key(row)

        if key in index:
            raise ValueError("Duplicate reading logical key")

        status = row["status"]

        if status not in {"ok", "error", "truncated"}:
            raise ValueError("Invalid reading status")

        passed = row["all_four_correct"]

        if status == "ok":

            if passed is not None and type(passed) is not bool:
                raise TypeError("Invalid reading pass value")

        elif passed is not None:

            raise ValueError(
                "Failed reading record has pass value"
            )

        index[key] = {
            "status": status,
            "passed": passed,
        }

    return index


def reading_pass_sensitivity(contrast_report, reading_rows):
    """Filter complete case contrasts by paired reading status."""

    split = contrast_report["split"]

    if split not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    index = index_reading_results(
        reading_rows,
        expected_split=split,
    )

    model_id = contrast_report["model_id"]
    variants = contrast_report["variants"]

    included = []
    excluded = []

    for case in contrast_report["case_differences"]:

        case_id = case["case_id"]

        reasons = []

        for variant in variants:

            for modality in ("text", "image"):

                quality = (
                    "clean" if modality == "image"
                    else "not_applicable"
                )

                key = (
                    split,
                    case_id,
                    variant,
                    model_id,
                    modality,
                    quality,
                )

                reading = index.get(key)

                if reading is None:
                    reason = "missing_reading_probe"

                elif reading["status"] != "ok":
                    reason = "reading_technical_failure"

                elif reading["passed"] is None:
                    reason = "unresolved_reading"

                elif reading["passed"] is False:
                    reason = "reading_failure"

                else:
                    continue

                reasons.append({
                    "variant": variant,
                    "modality": modality,
                    "reason": reason,
                })

        if reasons:

            excluded.append({
                "case_id": case_id,
                "reasons": reasons,
            })

        else:

            included.append(deepcopy(case))

    return {
        "analysis_stage": "preliminary_reading_sensitivity",
        "split": split,
        "model_id": model_id,
        "condition": contrast_report["condition"],
        "variants": list(variants),
        "direction": contrast_report["direction"],
        "primary_complete_case_count": (
            contrast_report["complete_case_count"]
        ),
        "sensitivity_case_count": len(included),
        "reading_excluded_case_count": len(excluded),
        "case_differences": included,
        "reading_exclusions": excluded,
        "eligible_for_final_analysis": False,
    }
