"""Build metadata-blinded human annotation packages."""

import json

from evaluation.blinding import (
    build_blind_lookup,
    blind_order,
)

from evaluation.judge_input import (
    build_judge_input,
    canonical_json,
    sha256_text,
)


EXPORT_VERSION = "0.1.0"


PUBLIC_FIELDS = {
    "evaluation_id",
    "canonical_source_text",
    "generated_response_text",
    "protected_values",
    "source_dob",
    "clinical_facts",
    "task_requirements",
}


def validate_task_requirements(task_requirements):
    """Require an explicit condition-to-task mapping."""

    if not isinstance(task_requirements, dict):
        raise TypeError(
            "Task requirements must be a dictionary"
        )

    if set(task_requirements) != {"D0", "D1"}:
        raise ValueError(
            "Task requirements must define D0 and D1"
        )

    for condition, value in task_requirements.items():
        if not isinstance(value, str):
            raise TypeError(
                f"{condition} requirements must be text"
            )

        if not value.strip():
            raise ValueError(
                f"{condition} requirements cannot be empty"
            )

    if task_requirements["D0"] == task_requirements["D1"]:
        raise ValueError(
            "D0 and D1 task requirements must differ"
        )


def extract_public_payload(messages):
    """Extract only the allowlisted evaluation data."""

    if len(messages) != 2:
        raise ValueError(
            "Unexpected judge message structure"
        )

    if (
        messages[0]["role"] != "system"
        or messages[1]["role"] != "user"
    ):
        raise ValueError(
            "Unexpected judge message roles"
        )

    user_content = messages[1]["content"]

    parts = user_content.split("\n", 1)

    if len(parts) != 2:
        raise ValueError(
            "Missing structured evaluation payload"
        )

    payload = json.loads(parts[1])

    if not isinstance(payload, dict):
        raise ValueError(
            "Evaluation payload must be an object"
        )

    if set(payload) != PUBLIC_FIELDS:
        raise ValueError(
            "Unexpected public payload fields"
        )

    return payload


def build_annotation_export(
    records,
    *,
    key,
    task_requirements,
):
    """Prepare public and private annotation artifacts.

    Records must already be selected and validated.

    This function does not write files, select the
    reliability sample, or perform API calls.
    """

    validate_task_requirements(task_requirements)

    records = list(records)

    if not records:
        raise ValueError(
            "Cannot export an empty record collection"
        )

    splits = {
        record["experiment_result"]["split"]
        for record in records
    }

    if len(splits) != 1:
        raise ValueError(
            "Mixed dataset splits are not allowed"
        )

    lookup = build_blind_lookup(
        records,
        key=key,
    )

    run_index = {
        record["experiment_result"]["run_id"]: record
        for record in records
    }

    ordered_ids = blind_order(
        lookup.keys(),
        key=key,
    )

    public_items = []
    private_items = {}

    artifact_hashes = None

    for evaluation_id in ordered_ids:

        run_id = lookup[evaluation_id]

        record = run_index[run_id]

        experiment = record["experiment_result"]

        condition = experiment["condition"]

        prepared = build_judge_input(
            evaluation_id=evaluation_id,
            ground_truth=record["ground_truth"],
            experiment_record=experiment,
            task_requirements=(
                task_requirements[condition]
            ),
        )

        payload = extract_public_payload(
            prepared["messages"]
        )

        provenance = prepared["provenance"]

        current_hashes = {
            field: provenance[field]
            for field in (
                "judge_prompt_sha256",
                "codebook_sha256",
                "judge_schema_sha256",
            )
        }

        if artifact_hashes is None:
            artifact_hashes = current_hashes

        elif current_hashes != artifact_hashes:
            raise ValueError(
                "Evaluation artifacts changed during export"
            )

        payload_hash = sha256_text(
            canonical_json(payload)
        )

        public_items.append(payload)

        private_items[evaluation_id] = {
            "source_run_id": run_id,
            "condition": condition,
            "split": experiment["split"],
            "public_payload_sha256": payload_hash,
            "provenance": provenance,
        }

    public_content = {
        "export_version": EXPORT_VERSION,
        "record_count": len(public_items),
        "evaluation_artifacts": artifact_hashes,
        "items": public_items,
    }

    package_hash = sha256_text(
        canonical_json(public_content)
    )

    public_package = {
        **public_content,
        "package_sha256": package_hash,
    }

    private_lookup = {
        "export_version": EXPORT_VERSION,
        "record_count": len(private_items),
        "package_sha256": package_hash,
        "items": private_items,
    }

    return {
        "public_package": public_package,
        "private_lookup": private_lookup,
    }
