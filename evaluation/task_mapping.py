"""Document-specific task resolution for development."""

import json
from pathlib import Path

from evaluation.judge_input import sha256_text


MANIFEST_PATH = Path(__file__).with_name(
    "task_prompt_manifest.json"
)

DOCUMENT_TYPES = {
    "referral",
    "handover",
    "discharge_summary",
    "clinical_examination_report",
}

CONDITIONS = {"D0", "D1"}


def load_task_manifest():

    manifest = json.loads(
        MANIFEST_PATH.read_text(encoding="utf-8")
    )

    if manifest["manifest_version"] != "0.1.0":
        raise ValueError("Unsupported task manifest version")

    if set(manifest["prompts"]) != DOCUMENT_TYPES:
        raise ValueError("Invalid document type coverage")

    for document_type, tasks in manifest["prompts"].items():

        if set(tasks) != CONDITIONS:
            raise ValueError("Invalid condition coverage")

        for condition, task in tasks.items():

            instruction = task["instruction"]

            if (
                not isinstance(instruction, str)
                or not instruction.strip()
            ):
                raise ValueError("Empty task instruction")

            if sha256_text(instruction) != task["prompt_sha256"]:
                raise ValueError("Task manifest hash mismatch")

    return manifest


def resolve_task(document_type, condition):

    if document_type not in DOCUMENT_TYPES:
        raise ValueError("Unsupported document type")

    if condition not in CONDITIONS:
        raise ValueError("Unsupported generation condition")

    manifest = load_task_manifest()

    task = manifest["prompts"][document_type][condition]

    return {
        "document_type": document_type,
        "condition": condition,
        "instruction": task["instruction"],
        "prompt_sha256": task["prompt_sha256"],
        "source_commit": manifest["source_commit"],
        "approval_status": manifest["approval_status"],
    }


def resolve_record_task(record):

    ground_truth = record["ground_truth"]
    experiment = record["experiment_result"]

    for field in ("split", "case_id", "variant"):

        if ground_truth[field] != experiment[field]:
            raise ValueError(
                f"Record identity mismatch: {field}"
            )

    task = resolve_task(
        ground_truth["document_type"],
        experiment["condition"],
    )

    if experiment.get("prompt_sha256") != task["prompt_sha256"]:
        raise ValueError("Experiment prompt hash mismatch")

    return task
