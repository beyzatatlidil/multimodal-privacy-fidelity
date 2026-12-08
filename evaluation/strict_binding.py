"""Bind development evaluations to complete input records."""

from evaluation.judge_input import (
    build_judge_input,
    canonical_json,
    sha256_text,
)

from evaluation.task_mapping import (
    MANIFEST_PATH,
    resolve_record_task,
)

from evaluation.blinding import (
    is_valid_evaluation_id,
)


def full_ground_truth_hash(ground_truth):

    if not isinstance(ground_truth, dict):
        raise TypeError("Ground truth must be an object")

    return sha256_text(
        canonical_json(ground_truth)
    )


def build_strict_input(record, *, evaluation_id):

    if not is_valid_evaluation_id(evaluation_id):
        raise ValueError("Invalid blinded evaluation ID")

    ground_truth = record["ground_truth"]
    experiment = record["experiment_result"]

    if experiment["split"] != "development":
        raise ValueError(
            "Strict integration is development-only"
        )

    if experiment["status"] != "ok":
        raise ValueError("Unsuccessful experiment")

    task = resolve_record_task(record)

    prepared = build_judge_input(
        evaluation_id=evaluation_id,
        ground_truth=ground_truth,
        experiment_record=experiment,
        task_requirements=task["instruction"],
    )

    binding = {
        "binding_version": "0.1.0",
        "evaluation_id": evaluation_id,
        "source_run_id": experiment["run_id"],
        "ground_truth_sha256": full_ground_truth_hash(
            ground_truth
        ),
        "experiment_record_sha256": sha256_text(
            canonical_json(experiment)
        ),
        "experiment_prompt_sha256": task["prompt_sha256"],
        "task_manifest_sha256": sha256_text(
            MANIFEST_PATH.read_text(encoding="utf-8")
        ),
        "task_source_commit": task["source_commit"],
        "judge_provenance": prepared["provenance"],
    }

    return {
        "prepared_input": prepared,
        "binding": binding,
        "binding_sha256": sha256_text(
            canonical_json(binding)
        ),
        "eligible_for_final_analysis": False,
        "approved_for_execution": False,
    }


def verify_strict_input(record, bound_input):

    rebuilt = build_strict_input(
        record,
        evaluation_id=bound_input["binding"]["evaluation_id"],
    )

    if rebuilt != bound_input:
        raise ValueError("Strict input binding mismatch")

    return True
