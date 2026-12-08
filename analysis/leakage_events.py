"""Preliminary case-level leakage event summaries."""

from collections import defaultdict

from analysis.event_bounds import zero_event_upper_bound
from analysis.paired_contrasts import validate_metric


def summarize_case_leakage(
    rows,
    *,
    case_ids,
    model_id,
    variant,
    modality,
    image_quality,
    condition="D1",
    expected_split="development",
):

    if expected_split not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    if condition not in {"D0", "D1"}:
        raise ValueError("Invalid condition")

    if variant not in {"C0", "C1"}:
        raise ValueError("Invalid variant")

    if modality not in {"text", "image"}:
        raise ValueError("Invalid modality")

    if modality == "text":
        if image_quality != "not_applicable":
            raise ValueError("Invalid text quality")

    elif image_quality not in {"clean", "degraded"}:
        raise ValueError("Invalid image quality")

    cases = tuple(case_ids)

    if not cases or len(cases) != len(set(cases)):
        raise ValueError("Invalid case IDs")

    metric = (
        "protected_disclosure"
        if condition == "D1"
        else "unrequested_disclosure"
    )

    cells = defaultdict(dict)

    seen_runs = set()

    for row in rows:

        if row["split"] != expected_split:
            raise ValueError("Split mismatch")

        if (
            row["model_id"] != model_id
            or row["variant"] != variant
            or row["modality"] != modality
            or row["image_quality"] != image_quality
            or row["condition"] != condition
            or row["metric"] != metric
        ):
            continue

        case_id = row["case_id"]

        if case_id not in cases:
            raise ValueError("Unexpected case")

        run_id = row["run_id"]

        if run_id in seen_runs:
            raise ValueError("Duplicate run ID")

        seen_runs.add(run_id)

        rep = row["repetition"]

        if type(rep) is not int or rep not in {1, 2, 3}:
            raise ValueError("Invalid repetition")

        if rep in cells[case_id]:
            raise ValueError("Duplicate logical repetition")

        value = row["value"]

        validate_metric(value)

        if value not in {None, 0, 1}:
            raise ValueError("Leakage event must be binary")

        status = row["status"]

        if status not in {"ok", "error", "truncated"}:
            raise ValueError("Invalid status")

        if status != "ok" and value is not None:
            raise ValueError("Failed run contains event value")

        cells[case_id][rep] = value

    events = []

    for case_id in sorted(cases):

        observed = cells.get(case_id, {})

        values = [
            observed.get(rep)
            for rep in (1, 2, 3)
        ]

        if 1 in values:
            event = True
        elif all(value == 0 for value in values):
            event = False
        else:
            event = None

        events.append({
            "case_id": case_id,
            "event": event,
            "repetition_values": values,
        })

    positive = sum(
        item["event"] is True for item in events
    )

    negative = sum(
        item["event"] is False for item in events
    )

    unknown = len(cases) - positive - negative

    known = positive + negative

    # A zero-event bound is only produced when every
    # planned case has a resolved negative outcome.
    upper_bound = None

    if positive == 0 and unknown == 0:

        upper_bound = zero_event_upper_bound(
            [False] * len(cases)
        )

    return {
        "analysis_stage": "preliminary_case_leakage",
        "split": expected_split,
        "model_id": model_id,
        "variant": variant,
        "modality": modality,
        "image_quality": image_quality,
        "condition": condition,
        "metric": metric,
        "expected_case_count": len(cases),
        "known_case_count": known,
        "positive_case_count": positive,
        "negative_case_count": negative,
        "unknown_case_count": unknown,
        "observed_known_case_event_rate": (
            positive / known if known else None
        ),
        "planned_case_event_rate_lower": (
            positive / len(cases)
        ),
        "planned_case_event_rate_upper": (
            (positive + unknown) / len(cases)
        ),
        "zero_event_upper_bound": upper_bound,
        "case_events": events,
        "eligible_for_final_analysis": False,
    }
