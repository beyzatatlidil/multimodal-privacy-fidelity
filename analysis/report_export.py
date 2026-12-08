"""Versioned, offline, preliminary statistical report export."""

import hashlib
import json

from pathlib import Path


REPORT_VERSION = "0.1.0"


def canonical_bytes(value):

    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def validate_preliminary_sections(value):

    if isinstance(value, dict):

        if (
            "eligible_for_final_analysis" in value
            and value["eligible_for_final_analysis"]
            is not False
        ):
            raise ValueError("Final analysis is not permitted")

        for child in value.values():
            validate_preliminary_sections(child)

    elif isinstance(value, list):

        for child in value:
            validate_preliminary_sections(child)


def build_preliminary_report(
    *,
    split,
    source_commits,
    sections,
):

    if split not in {"fixture", "development"}:
        raise ValueError("Confirmatory analysis remains locked")

    if set(source_commits) != {
        "researcher_a",
        "researcher_b",
    }:
        raise ValueError("Both source commits required")

    for commit in source_commits.values():

        if (
            not isinstance(commit, str)
            or len(commit) != 40
            or any(c not in "0123456789abcdef" for c in commit)
        ):
            raise ValueError("Invalid source commit")

    if not isinstance(sections, dict) or not sections:
        raise ValueError("Report sections required")

    # Detach the report from caller-owned mutable objects.
    clean_sections = json.loads(
        canonical_bytes(sections)
    )

    validate_preliminary_sections(clean_sections)

    report = {
        "report_version": REPORT_VERSION,
        "analysis_stage": "preliminary",
        "split": split,
        "source_commits": dict(source_commits),
        "sections": clean_sections,
        "limitations": [
            "Not eligible for confirmatory inference.",
            "Semantic annotations may require adjudication.",
            "Missing values must not be interpreted as zero.",
            "Reading validity requires separate approval.",
        ],
        "eligible_for_final_analysis": False,
    }

    report["report_sha256"] = hashlib.sha256(
        canonical_bytes(report)
    ).hexdigest()

    return report


def verify_preliminary_report(report):

    payload = dict(report)

    stored_hash = payload.pop("report_sha256")

    expected = hashlib.sha256(
        canonical_bytes(payload)
    ).hexdigest()

    if stored_hash != expected:
        raise ValueError("Report integrity mismatch")

    if payload["split"] not in {"fixture", "development"}:
        raise ValueError("Invalid preliminary split")

    if payload["analysis_stage"] != "preliminary":
        raise ValueError("Invalid analysis stage")

    if payload["report_version"] != REPORT_VERSION:
        raise ValueError("Unsupported report version")

    if payload["eligible_for_final_analysis"] is not False:
        raise ValueError("Final analysis remains locked")

    validate_preliminary_sections(payload)

    return True


def export_preliminary_report(report, path):

    verify_preliminary_report(report)

    path = Path(path)

    content = json.dumps(
        report,
        indent=2,
        ensure_ascii=False,
        allow_nan=False,
    ) + "\n"

    # Do not overwrite existing evidence.
    with path.open("x", encoding="utf-8", newline="\n") as handle:

        handle.write(content)

    return path
