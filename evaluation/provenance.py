"""Verification of evaluation protocol provenance."""

import hashlib
import re

from evaluation.judge_input import (
    PROMPT_PATH,
    CODEBOOK_PATH,
    SCHEMA_PATH,
    build_judge_input,
)


HASH_PATTERN = re.compile(r"[0-9a-f]{64}")

ARTIFACTS = {
    "judge_prompt_sha256": PROMPT_PATH,
    "codebook_sha256": CODEBOOK_PATH,
    "judge_schema_sha256": SCHEMA_PATH,
}

REQUIRED_HASHES = {
    "source_sha256",
    "response_sha256",
    "task_requirements_sha256",
    "judge_prompt_sha256",
    "codebook_sha256",
    "judge_schema_sha256",
    "judge_messages_sha256",
}


def verify_artifact_provenance(provenance):
    """Verify required hashes and current protocol files."""

    for field in REQUIRED_HASHES:

        value = provenance.get(field)

        if (
            not isinstance(value, str)
            or HASH_PATTERN.fullmatch(value) is None
        ):
            raise ValueError(
                f"Invalid provenance hash: {field}"
            )

    for field, path in ARTIFACTS.items():

        actual_hash = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        if provenance[field] != actual_hash:
            raise ValueError(
                f"Artifact provenance mismatch: {field}"
            )


def verify_full_provenance(
    record,
    provenance,
    *,
    task_requirements,
):
    """Rebuild the original evaluation input."""

    verify_artifact_provenance(provenance)

    rebuilt = build_judge_input(
        evaluation_id=provenance["evaluation_id"],
        ground_truth=record["ground_truth"],
        experiment_record=record["experiment_result"],
        task_requirements=task_requirements,
    )

    expected = rebuilt["provenance"]

    if expected != provenance:

        mismatches = sorted(
            field
            for field in set(expected) | set(provenance)
            if expected.get(field)
            != provenance.get(field)
        )

        raise ValueError(
            "Full provenance mismatch: "
            + ", ".join(mismatches)
        )

    return True
