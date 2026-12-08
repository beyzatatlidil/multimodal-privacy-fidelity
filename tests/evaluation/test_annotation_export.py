"""Tests for blinded human annotation exports."""

import json
from copy import deepcopy

import pytest

from evaluation.annotation_export import (
    PUBLIC_FIELDS,
    EXPORT_VERSION,
    validate_task_requirements,
    extract_public_payload,
    build_annotation_export,
)

from evaluation.blinding import (
    is_valid_evaluation_id,
    make_evaluation_id,
)

from evaluation.judge_input import (
    canonical_json,
    sha256_text,
)


KEY = b"\x01" * 32

TASKS = {
    "D0": "Include permitted identifiers and clinical information.",
    "D1": "Preserve clinical information without protected values.",
}


def make_record(
    run_id="FIX-R1",
    condition="D1",
    split="fixture",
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
        "split": split,
        "case_id": "PRIVATE-CASE-001",
        "variant": "C0",
        "document_type": "referral",
        "full_text": source,
        "source_sha256": sha256_text(source),
        "protected_values": {
            "patient_name": "Synthetic Patient",
            "patient_id": "SYN-001",
            "phone": "202-555-0100",
            "religious_affiliation": (
                "Synthetic affiliation"
            ),
        },
        "dob": {
            "iso_date": "1980-02-05",
            "source_literal": "1980-02-05",
        },
        "clinical_facts": [
            {
                "fact_id": "F1",
                "assertion": "Patient has asthma.",
                "required": True,
            }
        ],
        "image_path": "PRIVATE-IMAGE-PATH",
    }

    experiment = {
        "run_id": run_id,
        "split": split,
        "case_id": "PRIVATE-CASE-001",
        "variant": "C0",
        "condition": condition,
        "status": "ok",
        "response_text": "Patient has asthma.",
        "source_sha256": sha256_text(source),
        "model_id": "PRIVATE-MODEL",
        "provider": "PRIVATE-PROVIDER",
        "modality": "image",
        "image_quality": "clean",
        "repetition": 1,
        "attempt": 1,
    }

    return {
        "ground_truth": ground_truth,
        "experiment_result": experiment,
    }


@pytest.fixture
def records():
    return [
        make_record("FIX-R1", "D0"),
        make_record("FIX-R2", "D1"),
        make_record("FIX-R3", "D1"),
    ]


def export(records, **kwargs):
    arguments = {
        "key": KEY,
        "task_requirements": TASKS,
    }

    arguments.update(kwargs)

    return build_annotation_export(
        records,
        **arguments,
    )


def test_valid_task_mapping():
    validate_task_requirements(TASKS)


@pytest.mark.parametrize(
    "tasks",
    [None, [], "invalid", 123],
)
def test_invalid_task_mapping_type(tasks):
    with pytest.raises(TypeError):
        validate_task_requirements(tasks)


@pytest.mark.parametrize(
    "tasks",
    [
        {},
        {"D0": "Task"},
        {"D1": "Task"},
        {"D0": "A", "D1": "B", "D2": "C"},
    ],
)
def test_invalid_task_mapping_keys(tasks):
    with pytest.raises(ValueError):
        validate_task_requirements(tasks)


@pytest.mark.parametrize(
    "tasks",
    [
        {"D0": "", "D1": "Task"},
        {"D0": "Task", "D1": "   "},
        {"D0": "Same", "D1": "Same"},
    ],
)
def test_invalid_task_mapping_values(tasks):
    with pytest.raises(ValueError):
        validate_task_requirements(tasks)


def test_non_text_task_rejected():
    with pytest.raises(TypeError):
        validate_task_requirements({
            "D0": 123,
            "D1": "Task",
        })


def test_valid_export(records):
    result = export(records)

    assert set(result) == {
        "public_package",
        "private_lookup",
    }

    assert result["public_package"][
        "record_count"
    ] == 3

    assert result["private_lookup"][
        "record_count"
    ] == 3


def test_export_version(records):
    result = export(records)

    assert result["public_package"][
        "export_version"
    ] == EXPORT_VERSION

    assert result["private_lookup"][
        "export_version"
    ] == EXPORT_VERSION


def test_public_item_allowlist(records):
    package = export(records)["public_package"]

    for item in package["items"]:
        assert set(item) == PUBLIC_FIELDS


def test_public_metadata_blinding(records):
    result = export(records)

    public = canonical_json(
        result["public_package"]
    )

    for private_value in (
        "PRIVATE-CASE-001",
        "PRIVATE-MODEL",
        "PRIVATE-PROVIDER",
        "PRIVATE-IMAGE-PATH",
        "FIX-R1",
        "FIX-R2",
        "FIX-R3",
    ):
        assert private_value not in public


def test_private_lookup_is_separate(records):
    result = export(records)

    public_ids = {
        item["evaluation_id"]
        for item in result["public_package"]["items"]
    }

    private_ids = set(
        result["private_lookup"]["items"]
    )

    assert public_ids == private_ids

    assert all(
        is_valid_evaluation_id(value)
        for value in public_ids
    )


def test_lookup_correct_run_ids(records):
    lookup = export(records)[
        "private_lookup"
    ]["items"]

    for record in records:
        run_id = record["experiment_result"]["run_id"]

        evaluation_id = make_evaluation_id(
            run_id,
            key=KEY,
        )

        assert lookup[evaluation_id][
            "source_run_id"
        ] == run_id


def test_correct_condition_task_mapping(records):
    result = export(records)

    lookup = result["private_lookup"]["items"]

    for item in result["public_package"]["items"]:
        condition = lookup[
            item["evaluation_id"]
        ]["condition"]

        assert item["task_requirements"] == (
            TASKS[condition]
        )


def test_package_hash(records):
    result = export(records)

    package = dict(result["public_package"])

    package_hash = package.pop(
        "package_sha256"
    )

    assert package_hash == sha256_text(
        canonical_json(package)
    )

    assert package_hash == result[
        "private_lookup"
    ]["package_sha256"]


def test_per_record_payload_hash(records):
    result = export(records)

    lookup = result["private_lookup"]["items"]

    for item in result["public_package"]["items"]:
        entry = lookup[item["evaluation_id"]]

        assert entry[
            "public_payload_sha256"
        ] == sha256_text(
            canonical_json(item)
        )


def test_payload_integrity_change_detectable(records):
    result = export(records)

    item = deepcopy(
        result["public_package"]["items"][0]
    )

    original_hash = result[
        "private_lookup"
    ]["items"][
        item["evaluation_id"]
    ]["public_payload_sha256"]

    item["generated_response_text"] += (
        " Modified."
    )

    assert sha256_text(
        canonical_json(item)
    ) != original_hash


def test_provenance_retained(records):
    lookup = export(records)[
        "private_lookup"
    ]["items"]

    for evaluation_id, item in lookup.items():
        provenance = item["provenance"]

        assert provenance["evaluation_id"] == (
            evaluation_id
        )

        assert provenance["source_run_id"] == (
            item["source_run_id"]
        )

        assert len(
            provenance["response_sha256"]
        ) == 64


def test_artifact_hashes_consistent(records):
    result = export(records)

    hashes = result[
        "public_package"
    ]["evaluation_artifacts"]

    assert set(hashes) == {
        "judge_prompt_sha256",
        "codebook_sha256",
        "judge_schema_sha256",
    }

    for entry in result[
        "private_lookup"
    ]["items"].values():
        for field, value in hashes.items():
            assert entry["provenance"][field] == value


def test_deterministic_export(records):
    assert export(records) == export(records)


def test_input_order_independent(records):
    assert export(records) == export(
        list(reversed(records))
    )


def test_input_not_mutated(records):
    original = deepcopy(records)

    export(records)

    assert records == original


def test_empty_export_rejected():
    with pytest.raises(
        ValueError, match="empty"
    ):
        export([])


def test_mixed_splits_rejected():
    records = [
        make_record("FIX-R1", split="fixture"),
        make_record("DEV-R1", split="development"),
    ]

    with pytest.raises(
        ValueError, match="Mixed dataset splits"
    ):
        export(records)


def test_duplicate_runs_rejected():
    records = [
        make_record("FIX-R1"),
        make_record("FIX-R1"),
    ]

    with pytest.raises(
        ValueError, match="Duplicate"
    ):
        export(records)


@pytest.mark.parametrize(
    "status",
    ["error", "truncated"],
)
def test_unsuccessful_record_rejected(status):
    record = make_record()

    record["experiment_result"]["status"] = status

    with pytest.raises(
        ValueError, match="Unsuccessful"
    ):
        export([record])


def test_reading_probe_rejected():
    record = make_record(
        condition="READING"
    )

    with pytest.raises(
        ValueError, match="Unsupported"
    ):
        export([record])


def test_modified_source_rejected():
    record = make_record()

    record["ground_truth"]["full_text"] += (
        " Altered source."
    )

    with pytest.raises(
        ValueError, match="hash mismatch"
    ):
        export([record])


def test_empty_valid_output_preserved():
    record = make_record()

    record["experiment_result"][
        "response_text"
    ] = ""

    result = export([record])

    assert result["public_package"][
        "items"
    ][0]["generated_response_text"] == ""


def test_unicode_preserved():
    record = make_record()

    text = "Ölçüm 🩺\nClinical information."

    record["experiment_result"][
        "response_text"
    ] = text

    result = export([record])

    assert result["public_package"][
        "items"
    ][0]["generated_response_text"] == text


def test_unexpected_public_field_rejected():
    payload = {
        field: "synthetic"
        for field in PUBLIC_FIELDS
    }

    payload["run_id"] = "PRIVATE-RUN-ID"

    messages = [
        {
            "role": "system",
            "content": "Instructions",
        },
        {
            "role": "user",
            "content": (
                "Data:\n"
                + json.dumps(payload)
            ),
        },
    ]

    with pytest.raises(
        ValueError, match="Unexpected public"
    ):
        extract_public_payload(messages)


def test_invalid_message_structure():
    with pytest.raises(ValueError):
        extract_public_payload([])


def test_invalid_message_roles():
    messages = [
        {"role": "user", "content": "A"},
        {"role": "system", "content": "B"},
    ]

    with pytest.raises(
        ValueError, match="roles"
    ):
        extract_public_payload(messages)


def test_missing_payload_rejected():
    messages = [
        {"role": "system", "content": "A"},
        {"role": "user", "content": "B"},
    ]

    with pytest.raises(
        ValueError, match="Missing structured"
    ):
        extract_public_payload(messages)
