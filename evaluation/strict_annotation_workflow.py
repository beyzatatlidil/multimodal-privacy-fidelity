"""Development-only document-specific annotation workflow."""

from collections import defaultdict

from evaluation.annotation_export import build_annotation_export
from evaluation.annotation_import import import_annotations
from evaluation.blinding import make_evaluation_id

from evaluation.strict_binding import (
    build_strict_input,
    verify_strict_input,
)

from evaluation.task_mapping import resolve_task


def task_requirements_for(document_type):

    return {
        condition: resolve_task(
            document_type, condition
        )["instruction"]
        for condition in ("D0", "D1")
    }


def group_records(records):

    groups = defaultdict(list)
    seen = set()

    for record in records:

        experiment = record["experiment_result"]

        run_id = experiment["run_id"]

        if run_id in seen:
            raise ValueError("Duplicate source run")

        seen.add(run_id)

        document_type = record[
            "ground_truth"
        ]["document_type"]

        groups[document_type].append(record)

    if not groups:
        raise ValueError("No records available")

    return groups


def build_strict_exports(records, *, key):

    groups = group_records(records)

    public_packages = {}
    private_packages = {}

    for document_type in sorted(groups):

        group = groups[document_type]

        bindings = {}

        for record in group:

            evaluation_id = make_evaluation_id(
                record["experiment_result"]["run_id"],
                key=key,
            )

            bindings[evaluation_id] = build_strict_input(
                record,
                evaluation_id=evaluation_id,
            )

        exported = build_annotation_export(
            group,
            key=key,
            task_requirements=task_requirements_for(
                document_type
            ),
        )

        public_packages[document_type] = (
            exported["public_package"]
        )

        private_packages[document_type] = {
            "private_lookup": exported["private_lookup"],
            "strict_bindings": bindings,
        }

    return {
        "public_packages": public_packages,
        "private_packages": private_packages,
        "eligible_for_final_analysis": False,
    }


def import_strict_submissions(
    submissions,
    *,
    public_packages,
    private_packages,
    records,
    key,
    expected_evaluator_id,
):

    records = list(records)

    expected = build_strict_exports(records, key=key)

    if public_packages != expected["public_packages"]:
        raise ValueError("Strict public package mismatch")

    if private_packages != expected["private_packages"]:
        raise ValueError("Strict private package mismatch")

    if set(submissions) != set(public_packages):
        raise ValueError("Submission group coverage mismatch")

    groups = group_records(records)

    results = {}

    for document_type in sorted(groups):

        private = private_packages[document_type]

        for record in groups[document_type]:

            evaluation_id = make_evaluation_id(
                record["experiment_result"]["run_id"],
                key=key,
            )

            verify_strict_input(
                record,
                private["strict_bindings"][evaluation_id],
            )

        results[document_type] = import_annotations(
            submissions[document_type],
            public_package=public_packages[document_type],
            private_lookup=private["private_lookup"],
            records=groups[document_type],
            key=key,
            task_requirements=task_requirements_for(
                document_type
            ),
            expected_evaluator_id=expected_evaluator_id,
            annotation_source="human",
        )

    return {
        "evaluator_id": expected_evaluator_id,
        "groups": results,
        "record_count": sum(
            result["record_count"]
            for result in results.values()
        ),
        "eligible_for_final_analysis": False,
    }
