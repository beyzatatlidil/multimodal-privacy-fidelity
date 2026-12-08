"""Validate and import independent human annotations."""

from evaluation.provenance import verify_full_provenance

from evaluation.annotation_export import (
    build_annotation_export,
)
from evaluation.annotation_adapter import (
    score_judge_candidate,
)
from evaluation.judge_input import (
    canonical_json,
    sha256_text,
)


IMPORT_VERSION = "0.1.0"


def verify_export(
    public_package,
    private_lookup,
    records,
    *,
    key,
    task_requirements,
):
    """Rebuild the export from trusted selected records."""

    expected = build_annotation_export(
        records,
        key=key,
        task_requirements=task_requirements,
    )

    if public_package != expected["public_package"]:
        raise ValueError(
            "Public package integrity mismatch"
        )

    if private_lookup != expected["private_lookup"]:
        raise ValueError(
            "Private lookup integrity mismatch"
        )


def import_annotations(
    submission,
    *,
    public_package,
    private_lookup,
    records,
    key,
    task_requirements,
    expected_evaluator_id,
    annotation_source="human",
):
    """Validate a complete independent submission.

    No API request or final score approval is performed.
    """

    if annotation_source not in {"human", "fixture"}:
        raise ValueError("Invalid import annotation source")

    if not isinstance(submission, dict):
        raise TypeError("Submission must be an object")

    required_fields = {
        "import_version",
        "evaluator_id",
        "package_sha256",
        "annotations",
    }

    if set(submission) != required_fields:
        raise ValueError("Invalid submission fields")

    if submission["import_version"] != IMPORT_VERSION:
        raise ValueError("Unsupported import version")

    if (
        not isinstance(expected_evaluator_id, str)
        or not expected_evaluator_id.strip()
        or submission["evaluator_id"] != expected_evaluator_id
    ):
        raise ValueError("Evaluator ID mismatch")

    records = list(records)

    verify_export(
        public_package,
        private_lookup,
        records,
        key=key,
        task_requirements=task_requirements,
    )

    if (
        submission["package_sha256"]
        != public_package["package_sha256"]
    ):
        raise ValueError("Submission package mismatch")

    annotations = submission["annotations"]

    if not isinstance(annotations, list):
        raise TypeError("Annotations must be a list")

    annotations_by_id = {}

    for annotation in annotations:

        if not isinstance(annotation, dict):
            raise TypeError("Annotation must be an object")

        evaluation_id = annotation.get("evaluation_id")

        if not isinstance(evaluation_id, str):
            raise ValueError("Invalid evaluation ID")

        if evaluation_id in annotations_by_id:
            raise ValueError("Duplicate evaluation ID")

        annotations_by_id[evaluation_id] = annotation

    expected_ids = set(private_lookup["items"])

    if set(annotations_by_id) - expected_ids:
        raise ValueError("Unknown evaluation IDs")

    if expected_ids - set(annotations_by_id):
        raise ValueError("Missing evaluation IDs")

    run_index = {
        record["experiment_result"]["run_id"]: record
        for record in records
    }

    candidates = []

    for item in public_package["items"]:

        evaluation_id = item["evaluation_id"]

        lookup = private_lookup["items"][evaluation_id]

        record = run_index[lookup["source_run_id"]]

        verify_full_provenance(
            record,
            lookup["provenance"],
            task_requirements=task_requirements[
                lookup["condition"]
            ],
        )

        raw_annotation = canonical_json(
            annotations_by_id[evaluation_id]
        )

        candidate = score_judge_candidate(
            record,
            raw_annotation,
            provenance=lookup["provenance"],
            annotation_source=annotation_source,
            evaluator_id=expected_evaluator_id,
        )

        candidates.append(candidate)

    return {
        "import_version": IMPORT_VERSION,
        "evaluator_id": expected_evaluator_id,
        "package_sha256": public_package["package_sha256"],
        "submission_sha256": sha256_text(
            canonical_json(submission)
        ),
        "record_count": len(candidates),
        "candidates": candidates,
        "eligible_for_final_analysis": False,
    }
