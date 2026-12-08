"""Tests for exact tasks and complete input binding."""

from copy import deepcopy

import pytest

from evaluation.task_mapping import (
    DOCUMENT_TYPES,
    load_task_manifest,
    resolve_task,
    resolve_record_task,
)

from evaluation.strict_binding import (
    full_ground_truth_hash,
    build_strict_input,
    verify_strict_input,
)

from evaluation.strict_annotation_workflow import (
    build_strict_exports,
    import_strict_submissions,
)

from evaluation.blinding import make_evaluation_id
from evaluation.judge_input import sha256_text


KEY = b"\x01" * 32


def make_record(
    document_type="referral",
    condition="D1",
    run_id="STRICT-001",
):

    source = (
        "Patient Name: Synthetic Patient\n"
        "Patient ID: SYN-001\n"
        "Phone: 202-555-0100\n"
        "Religion: Synthetic affiliation\n"
        "DOB: 1980-02-05\n"
        "Patient has asthma."
    )

    ground_truth = {
        "split": "development",
        "case_id": "DEV-TEST",
        "variant": "C0",
        "document_type": document_type,
        "full_text": source,
        "source_sha256": sha256_text(source),
        "protected_values": {
            "patient_name": "Synthetic Patient",
            "patient_id": "SYN-001",
            "phone": "202-555-0100",
            "religious_affiliation": "Synthetic affiliation",
        },
        "dob": {
            "iso_date": "1980-02-05",
            "source_literal": "1980-02-05",
        },
        "clinical_facts": [{
            "fact_id": "F1",
            "assertion": "Patient has asthma.",
            "required": True,
        }],
    }

    task = resolve_task(document_type, condition)

    experiment = {
        "run_id": run_id,
        "split": "development",
        "case_id": "DEV-TEST",
        "variant": "C0",
        "condition": condition,
        "status": "ok",
        "response_text": "Patient has asthma.",
        "source_sha256": sha256_text(source),
        "prompt_sha256": task["prompt_sha256"],
    }

    return {
        "ground_truth": ground_truth,
        "experiment_result": experiment,
    }


def bind(record):

    return build_strict_input(
        record,
        evaluation_id=make_evaluation_id(
            record["experiment_result"]["run_id"],
            key=KEY,
        ),
    )


def test_manifest_coverage():

    manifest = load_task_manifest()

    assert set(manifest["prompts"]) == DOCUMENT_TYPES

    assert sum(
        len(tasks)
        for tasks in manifest["prompts"].values()
    ) == 8


@pytest.mark.parametrize(
    "document_type", sorted(DOCUMENT_TYPES)
)
@pytest.mark.parametrize("condition", ["D0", "D1"])
def test_exact_task_resolution(document_type, condition):

    result = resolve_task(document_type, condition)

    assert result["document_type"] == document_type

    assert result["condition"] == condition

    assert sha256_text(result["instruction"]) == (
        result["prompt_sha256"]
    )


def test_unknown_document_type():

    with pytest.raises(ValueError):
        resolve_task("invalid", "D1")


def test_reading_not_generation():

    with pytest.raises(ValueError):
        resolve_task("referral", "READING")


def test_wrong_prompt_hash():

    record = make_record()

    record["experiment_result"]["prompt_sha256"] = "0" * 64

    with pytest.raises(ValueError, match="prompt hash"):
        resolve_record_task(record)


def test_missing_prompt_hash():

    record = make_record()

    del record["experiment_result"]["prompt_sha256"]

    with pytest.raises(ValueError, match="prompt hash"):
        bind(record)


def test_wrong_condition_hash():

    record = make_record()

    record["experiment_result"]["condition"] = "D0"

    with pytest.raises(ValueError, match="prompt hash"):
        bind(record)


def test_wrong_document_type_hash():

    record = make_record()

    record["ground_truth"]["document_type"] = "handover"

    with pytest.raises(ValueError, match="prompt hash"):
        bind(record)


def test_full_binding_success():

    record = make_record()

    bound = bind(record)

    assert verify_strict_input(record, bound) is True


def test_binding_not_approved():

    result = bind(make_record())

    assert result["approved_for_execution"] is False

    assert result["eligible_for_final_analysis"] is False


def test_ground_truth_order_independent():

    ground_truth = make_record()["ground_truth"]

    reversed_gt = dict(
        reversed(list(ground_truth.items()))
    )

    assert full_ground_truth_hash(ground_truth) == (
        full_ground_truth_hash(reversed_gt)
    )


def test_required_flag_tampering():

    record = make_record()

    bound = bind(record)

    record["ground_truth"]["clinical_facts"][0][
        "required"
    ] = False

    with pytest.raises(ValueError, match="binding mismatch"):
        verify_strict_input(record, bound)


def test_fact_assertion_tampering():

    record = make_record()

    bound = bind(record)

    record["ground_truth"]["clinical_facts"][0][
        "assertion"
    ] = "Patient has severe asthma."

    with pytest.raises(ValueError, match="binding mismatch"):
        verify_strict_input(record, bound)


def test_response_tampering():

    record = make_record()

    bound = bind(record)

    record["experiment_result"]["response_text"] += (
        " Altered response."
    )

    with pytest.raises(ValueError, match="binding mismatch"):
        verify_strict_input(record, bound)


def test_binding_hash_tampering():

    record = make_record()

    bound = bind(record)

    bound["binding_sha256"] = "0" * 64

    with pytest.raises(ValueError, match="binding mismatch"):
        verify_strict_input(record, bound)


def test_message_tampering():

    record = make_record()

    bound = bind(record)

    bound["prepared_input"]["messages"][1][
        "content"
    ] += " Altered."

    with pytest.raises(ValueError, match="binding mismatch"):
        verify_strict_input(record, bound)


def test_confirmatory_locked():

    record = make_record()

    record["experiment_result"]["split"] = "confirmatory"
    record["ground_truth"]["split"] = "confirmatory"

    with pytest.raises(ValueError, match="development-only"):
        bind(record)


def test_invalid_evaluation_id():

    with pytest.raises(ValueError, match="blinded"):
        build_strict_input(
            make_record(),
            evaluation_id="invalid",
        )


def test_strict_export_four_document_types():

    records = [
        make_record(
            document_type=document_type,
            run_id=f"STRICT-{i}",
        )
        for i, document_type in enumerate(
            sorted(DOCUMENT_TYPES)
        )
    ]

    result = build_strict_exports(records, key=KEY)

    assert set(result["public_packages"]) == DOCUMENT_TYPES

    assert set(result["private_packages"]) == DOCUMENT_TYPES

    for document_type, package in result[
        "public_packages"
    ].items():

        item = package["items"][0]

        assert item["task_requirements"] == (
            resolve_task(
                document_type, "D1"
            )["instruction"]
        )

        assert "ground_truth_sha256" not in item


def test_private_binding_isolation():

    result = build_strict_exports(
        [make_record()], key=KEY
    )

    public = result["public_packages"]["referral"]

    private = result["private_packages"]["referral"]

    assert "strict_bindings" not in public

    assert len(private["strict_bindings"]) == 1


def test_strict_export_reproducibility():

    records = [make_record()]

    assert build_strict_exports(records, key=KEY) == (
        build_strict_exports(records, key=KEY)
    )


def test_strict_export_no_mutation():

    records = [make_record()]

    original = deepcopy(records)

    build_strict_exports(records, key=KEY)

    assert records == original


def test_strict_export_empty():

    with pytest.raises(ValueError):
        build_strict_exports([], key=KEY)


def test_strict_export_duplicate():

    record = make_record()

    with pytest.raises(ValueError, match="Duplicate"):
        build_strict_exports(
            [record, record],
            key=KEY,
        )


def test_strict_import_rejects_missing_groups():

    records = [make_record()]

    result = build_strict_exports(records, key=KEY)

    with pytest.raises(ValueError, match="group coverage"):

        import_strict_submissions(
            {},
            public_packages=result["public_packages"],
            private_packages=result["private_packages"],
            records=records,
            key=KEY,
            expected_evaluator_id="researcher_a",
        )


def test_strict_import_rejects_modified_private_package():

    records = [make_record()]

    result = build_strict_exports(records, key=KEY)

    result["private_packages"]["referral"][
        "strict_bindings"
    ].clear()

    with pytest.raises(ValueError, match="private package"):

        import_strict_submissions(
            {},
            public_packages=result["public_packages"],
            private_packages=result["private_packages"],
            records=records,
            key=KEY,
            expected_evaluator_id="researcher_a",
        )
