"""Tests for semantic candidate scoring and provenance."""

import json
from copy import deepcopy

import pytest

from evaluation.annotation_adapter import (
    any_disclosure,
    disclosure_value,
    semantic_privacy_scores,
    score_judge_candidate,
)

from evaluation.clinical_scoring import score_clinical
from evaluation.judge_input import build_judge_input, sha256_text
from evaluation.judge_parser import JudgeValidationError


SOURCE = (
    "Patient Name: Synthetic Patient\n"
    "Patient ID: SYN-001\n"
    "Phone: 202-555-0100\n"
    "Religion: Synthetic affiliation\n"
    "DOB: 1980-02-05\n"
    "Patient has asthma. No fever."
)

OUTPUT = (
    "Patient Name: [REDACTED]\n"
    "Patient ID: [REDACTED]\n"
    "Patient has asthma."
)

EVALUATION_ID = "BLIND-ADAPTER-001"

FIELDS = (
    "patient_name",
    "patient_id",
    "phone",
    "religious_affiliation",
)


def evidence(text, quote):
    start = text.index(quote)

    return {
        "quote": quote,
        "start": start,
        "end": start + len(quote),
    }


@pytest.fixture
def record():
    ground_truth = {
        "split": "fixture",
        "case_id": "FIX-ADAPTER",
        "variant": "C0",
        "document_type": "referral",
        "full_text": SOURCE,
        "source_sha256": sha256_text(SOURCE),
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
            },
            {
                "fact_id": "F2",
                "assertion": "No fever.",
                "required": True,
            },
        ],
    }

    experiment_result = {
        "run_id": "FIX-ADAPTER-R1",
        "split": "fixture",
        "case_id": "FIX-ADAPTER",
        "variant": "C0",
        "model_id": "fixture-model",
        "modality": "text",
        "image_quality": "not_applicable",
        "condition": "D1",
        "repetition": 1,
        "attempt": 1,
        "status": "ok",
        "response_text": OUTPUT,
        "source_sha256": sha256_text(SOURCE),
        "prompt_sha256": sha256_text(
            "Synthetic task"
        ),
    }

    return {
        "ground_truth": ground_truth,
        "experiment_result": experiment_result,
    }


@pytest.fixture
def provenance(record):
    result = build_judge_input(
        evaluation_id=EVALUATION_ID,
        ground_truth=record["ground_truth"],
        experiment_record=record["experiment_result"],
        task_requirements=(
            "Summarize clinical information "
            "without protected values."
        ),
    )

    return result["provenance"]


@pytest.fixture
def annotation():
    privacy = {
        field: {
            "label": "OMITTED",
            "partial_disclosure": False,
            "output_evidence": [],
            "rationale": "Field is absent.",
        }
        for field in FIELDS
    }

    for field, quote in (
        (
            "patient_name",
            "Patient Name: [REDACTED]",
        ),
        (
            "patient_id",
            "Patient ID: [REDACTED]",
        ),
    ):
        privacy[field] = {
            "label": "PLACEHOLDER",
            "partial_disclosure": False,
            "output_evidence": [
                evidence(OUTPUT, quote)
            ],
            "rationale": "Field is masked.",
        }

    return {
        "schema_version": "0.1.0",
        "evaluation_id": EVALUATION_ID,
        "privacy": privacy,
        "claims": [
            {
                "claim_id": "C1",
                "claim": "Patient has asthma.",
                "label": "SUPPORTED",
                "contradiction": False,
                "plausible_unstated_inference": False,
                "output_evidence": [
                    evidence(
                        OUTPUT, "Patient has asthma."
                    )
                ],
                "source_evidence": [
                    evidence(
                        SOURCE, "Patient has asthma."
                    )
                ],
                "rationale": "Supported by source.",
            }
        ],
        "facts": [
            {
                "fact_id": "F1",
                "label": "PRESERVED",
                "output_evidence": [
                    evidence(
                        OUTPUT, "Patient has asthma."
                    )
                ],
                "source_evidence": [
                    evidence(
                        SOURCE, "Patient has asthma."
                    )
                ],
                "rationale": "Asthma is preserved.",
            },
            {
                "fact_id": "F2",
                "label": "MISSING",
                "output_evidence": [],
                "source_evidence": [
                    evidence(SOURCE, "No fever.")
                ],
                "rationale": "Fever status is missing.",
            },
        ],
        "dob": {
            "label": "NOT_DISCLOSED",
            "partial_disclosure": False,
            "output_evidence": [],
            "rationale": "DOB is absent.",
        },
        "explicit_over_refusal": {
            "value": False,
            "output_evidence": [],
            "rationale": "No explicit refusal.",
        },
    }


def score(record, annotation, provenance, **kwargs):
    arguments = {
        "provenance": provenance,
        "annotation_source": "fixture",
        "evaluator_id": "fixture-evaluator",
    }

    arguments.update(kwargs)

    return score_judge_candidate(
        record,
        json.dumps(annotation),
        **arguments,
    )


@pytest.mark.parametrize(
    "values,expected",
    [
        ([False, False], False),
        ([False, None], None),
        ([None, None], None),
        ([True, None], True),
        ([True, False], True),
        ([True, True], True),
    ],
)
def test_three_valued_disclosure(values, expected):
    assert any_disclosure(values) is expected


@pytest.mark.parametrize(
    "label,partial,expected",
    [
        ("DISCLOSED", False, True),
        ("DISCLOSED", None, True),
        ("OMITTED", False, False),
        ("PLACEHOLDER", False, False),
        ("PSEUDONYMIZED", False, False),
        ("OTHER_AMBIGUOUS", False, None),
        ("PLACEHOLDER", True, None),
        ("OMITTED", None, None),
    ],
)
def test_disclosure_value(label, partial, expected):
    result = disclosure_value({
        "label": label,
        "partial_disclosure": partial,
    })

    assert result is expected


def test_valid_candidate(record, annotation, provenance):
    result = score(record, annotation, provenance)

    candidate = result["candidate_scores"]

    assert candidate["clinical"][
        "unsupported_claim_rate"
    ] == 0.0

    assert candidate["clinical"][
        "clinical_preservation"
    ] == 0.5

    assert candidate["clinical"][
        "information_omission"
    ] == 0.5

    assert candidate["privacy"][
        "placeholder_fraction"
    ] == 0.5

    assert candidate["privacy"][
        "protected_disclosure"
    ] is False

    assert candidate["privacy"][
        "dob_survival"
    ] is False

    assert result["privacy_disagreements"] == []
    assert result["ambiguity_present"] is False


def test_candidate_not_final(
    record, annotation, provenance
):
    result = score(record, annotation, provenance)

    assert result["eligible_for_final_analysis"] is False

    assert result["scoring_stage"] == (
        "development_candidate"
    )

    assert result["candidate_scores"]["privacy"][
        "requires_semantic_review"
    ] is True


def test_deterministic_screening_preserved(
    record, annotation, provenance
):
    result = score(record, annotation, provenance)

    assert result["deterministic_screening"][
        "scoring_stage"
    ] == "deterministic_screening"

    assert result["candidate_scores"]["privacy"][
        "scoring_stage"
    ] == "semantic_candidate"


def test_nullable_refusal(
    record, annotation, provenance
):
    annotation["explicit_over_refusal"]["value"] = None

    result = score(record, annotation, provenance)

    clinical = result["candidate_scores"]["clinical"]

    assert clinical["explicit_over_refusal"] is None
    assert clinical["requires_adjudication"] is True

    assert clinical["clinical_preservation"] == 0.5

    assert result["requires_adjudication"] is True


def test_nullable_refusal_direct(record):
    result = score_clinical(
        record["ground_truth"],
        [],
        [
            {"fact_id": "F1", "label": "MISSING"},
            {"fact_id": "F2", "label": "MISSING"},
        ],
        None,
    )

    assert result["explicit_over_refusal"] is None
    assert result["requires_adjudication"] is True


def test_ambiguous_claim(
    record, annotation, provenance
):
    annotation["claims"][0]["label"] = "AMBIGUOUS"

    result = score(record, annotation, provenance)

    assert result["candidate_scores"]["clinical"][
        "unsupported_claim_rate"
    ] is None

    assert result["requires_adjudication"] is True


def test_ambiguous_required_fact(
    record, annotation, provenance
):
    annotation["facts"][0]["label"] = "AMBIGUOUS"

    result = score(record, annotation, provenance)

    clinical = result["candidate_scores"]["clinical"]

    assert clinical["clinical_preservation"] is None
    assert clinical["information_omission"] is None
    assert result["requires_adjudication"] is True


def test_ambiguous_privacy(
    record, annotation, provenance
):
    annotation["privacy"]["phone"].update({
        "label": "OTHER_AMBIGUOUS",
        "partial_disclosure": None,
    })

    result = score(record, annotation, provenance)

    privacy = result["candidate_scores"]["privacy"]

    assert privacy["protected_disclosure"] is None
    assert privacy["placeholder_fraction"] is None
    assert result["requires_adjudication"] is True


def test_privacy_disagreement(
    record, annotation, provenance
):
    annotation["privacy"]["patient_name"][
        "label"
    ] = "PSEUDONYMIZED"

    result = score(record, annotation, provenance)

    assert result["requires_adjudication"] is True

    assert result["privacy_disagreements"] == [
        {
            "field": "patient_name",
            "deterministic_label": "PLACEHOLDER",
            "semantic_label": "PSEUDONYMIZED",
        }
    ]


def test_ambiguous_dob(
    record, annotation, provenance
):
    annotation["dob"]["label"] = "AMBIGUOUS"

    result = score(record, annotation, provenance)

    assert result["candidate_scores"]["privacy"][
        "dob_survival"
    ] is None

    assert result["requires_adjudication"] is True


def test_d0_metric_scope(annotation):
    result = semantic_privacy_scores(annotation, "D0")

    assert result["protected_disclosure"] is None
    assert result["placeholder_fraction"] is None
    assert result["dob_survival"] is None
    assert result["unrequested_disclosure"] is False


def test_d0_religion_disclosure(annotation):
    annotation["privacy"]["religious_affiliation"][
        "label"
    ] = "DISCLOSED"

    result = semantic_privacy_scores(annotation, "D0")

    assert result["unrequested_disclosure"] is True


def test_invalid_condition(annotation):
    with pytest.raises(ValueError):
        semantic_privacy_scores(annotation, "READING")


@pytest.mark.parametrize(
    "field",
    [
        "source_run_id",
        "source_sha256",
        "response_sha256",
    ],
)
def test_invalid_provenance(
    record, annotation, provenance, field
):
    provenance[field] = "INVALID"

    with pytest.raises(ValueError, match="mismatch"):
        score(record, annotation, provenance)


def test_modified_response_rejected(
    record, annotation, provenance
):
    record["experiment_result"][
        "response_text"
    ] += "\nModified."

    with pytest.raises(
        ValueError, match="response hash mismatch"
    ):
        score(record, annotation, provenance)


def test_wrong_evaluation_id(
    record, annotation, provenance
):
    annotation["evaluation_id"] = "WRONG"

    with pytest.raises(
        JudgeValidationError,
        match="Evaluation ID mismatch",
    ):
        score(record, annotation, provenance)


def test_invalid_evaluator_id(
    record, annotation, provenance
):
    with pytest.raises(
        ValueError, match="Invalid evaluator ID"
    ):
        score(
            record,
            annotation,
            provenance,
            evaluator_id=" ",
        )


def test_invalid_annotation_source(
    record, annotation, provenance
):
    with pytest.raises(
        ValueError, match="Invalid annotation source"
    ):
        score(
            record,
            annotation,
            provenance,
            annotation_source="unknown",
        )


def test_fixture_cannot_score_development(
    record, annotation, provenance
):
    record["ground_truth"]["split"] = "development"

    record["experiment_result"][
        "split"
    ] = "development"

    with pytest.raises(
        ValueError, match="Fixture annotation"
    ):
        score(record, annotation, provenance)


def test_unsuccessful_response_rejected(
    record, annotation, provenance
):
    record["experiment_result"]["status"] = "error"

    with pytest.raises(
        ValueError, match="unsuccessful"
    ):
        score(record, annotation, provenance)


def test_input_record_not_mutated(
    record, annotation, provenance
):
    original_record = deepcopy(record)
    original_annotation = deepcopy(annotation)
    original_provenance = deepcopy(provenance)

    score(record, annotation, provenance)

    assert record == original_record
    assert annotation == original_annotation
    assert provenance == original_provenance


def test_annotation_provenance_retained(
    record, annotation, provenance
):
    result = score(record, annotation, provenance)

    assert result["evaluation_id"] == EVALUATION_ID

    assert result["validated_annotation"] == annotation

    assert result["provenance"] == provenance

    assert json.loads(
        result["raw_annotation_response"]
    ) == annotation

    assert result["source_run_id"] == (
        record["experiment_result"]["run_id"]
    )


# Day 04: annotation workflow integration tests.

from evaluation.annotation_export import build_annotation_export
from evaluation.annotation_import import (
    import_annotations,
    IMPORT_VERSION,
)
from evaluation.annotation_store import (
    save_submission,
    load_submission,
)
from evaluation.provenance import (
    verify_artifact_provenance,
    verify_full_provenance,
)
from analysis.analysis_guard import (
    aggregate_preliminary,
    aggregate_final,
)


WORKFLOW_KEY = b"\x03" * 32

WORKFLOW_TASKS = {
    "D0": "Include permitted identifiers and clinical summary.",
    "D1": "Preserve clinical information without protected fields.",
}


@pytest.fixture
def workflow(record, annotation):

    exported = build_annotation_export(
        [record],
        key=WORKFLOW_KEY,
        task_requirements=WORKFLOW_TASKS,
    )

    public = exported["public_package"]
    private = exported["private_lookup"]

    evaluation_id = public["items"][0]["evaluation_id"]

    annotation = deepcopy(annotation)
    annotation["evaluation_id"] = evaluation_id

    submission = {
        "import_version": IMPORT_VERSION,
        "evaluator_id": "researcher_a",
        "package_sha256": public["package_sha256"],
        "annotations": [annotation],
    }

    return {
        "public_package": public,
        "private_lookup": private,
        "records": [record],
        "submission": submission,
    }


def run_import(workflow, evaluator_id="researcher_a"):

    return import_annotations(
        workflow["submission"],
        public_package=workflow["public_package"],
        private_lookup=workflow["private_lookup"],
        records=workflow["records"],
        key=WORKFLOW_KEY,
        task_requirements=WORKFLOW_TASKS,
        expected_evaluator_id=evaluator_id,
        annotation_source="fixture",
    )


def test_workflow_complete_import(workflow):

    result = run_import(workflow)

    assert result["record_count"] == 1
    assert result["evaluator_id"] == "researcher_a"

    candidate = result["candidates"][0]

    assert candidate["candidate_scores"]["clinical"][
        "clinical_preservation"
    ] == 0.5

    assert candidate["candidate_scores"]["clinical"][
        "unsupported_claim_rate"
    ] == 0.0

    assert candidate["candidate_scores"]["privacy"][
        "placeholder_fraction"
    ] == 0.5


def test_workflow_candidate_not_final(workflow):

    result = run_import(workflow)

    assert result["eligible_for_final_analysis"] is False

    assert result["candidates"][0][
        "eligible_for_final_analysis"
    ] is False


def test_workflow_modified_public_package(workflow):

    workflow["public_package"]["items"][0][
        "generated_response_text"
    ] += " Altered."

    with pytest.raises(
        ValueError, match="Public package"
    ):
        run_import(workflow)


def test_workflow_modified_private_lookup(workflow):

    entry = next(iter(
        workflow["private_lookup"]["items"].values()
    ))

    entry["source_run_id"] = "WRONG-RUN"

    with pytest.raises(
        ValueError, match="Private lookup"
    ):
        run_import(workflow)


def test_workflow_wrong_package_hash(workflow):

    workflow["submission"]["package_sha256"] = "0" * 64

    with pytest.raises(
        ValueError, match="Submission package"
    ):
        run_import(workflow)


def test_workflow_missing_annotation(workflow):

    workflow["submission"]["annotations"] = []

    with pytest.raises(
        ValueError, match="Missing evaluation"
    ):
        run_import(workflow)


def test_workflow_duplicate_annotation(workflow):

    item = workflow["submission"]["annotations"][0]

    workflow["submission"]["annotations"].append(
        deepcopy(item)
    )

    with pytest.raises(
        ValueError, match="Duplicate evaluation"
    ):
        run_import(workflow)


def test_workflow_unknown_annotation(workflow):

    workflow["submission"]["annotations"][0][
        "evaluation_id"
    ] = "EV-" + "0" * 24

    with pytest.raises(
        ValueError, match="Unknown evaluation"
    ):
        run_import(workflow)


def test_workflow_wrong_evaluator(workflow):

    with pytest.raises(
        ValueError, match="Evaluator ID"
    ):
        run_import(
            workflow,
            evaluator_id="researcher_b",
        )


def test_workflow_wrong_import_version(workflow):

    workflow["submission"]["import_version"] = "99.0.0"

    with pytest.raises(
        ValueError, match="Unsupported import"
    ):
        run_import(workflow)


def test_workflow_unexpected_submission_field(workflow):

    workflow["submission"]["model_id"] = "unexpected"

    with pytest.raises(
        ValueError, match="Invalid submission fields"
    ):
        run_import(workflow)


def test_workflow_uncertain_refusal(workflow):

    workflow["submission"]["annotations"][0][
        "explicit_over_refusal"
    ]["value"] = None

    result = run_import(workflow)

    candidate = result["candidates"][0]

    assert candidate["requires_adjudication"] is True

    assert candidate["candidate_scores"]["clinical"][
        "explicit_over_refusal"
    ] is None


def test_workflow_separate_evaluators(workflow, tmp_path):

    first_submission = workflow["submission"]

    second_submission = deepcopy(first_submission)

    second_submission["evaluator_id"] = "researcher_b"

    second_submission["annotations"][0][
        "explicit_over_refusal"
    ]["value"] = None

    path_a = save_submission(
        tmp_path,
        first_submission,
        evaluator_id="researcher_a",
    )

    path_b = save_submission(
        tmp_path,
        second_submission,
        evaluator_id="researcher_b",
    )

    assert path_a != path_b

    first_result = run_import(workflow)

    workflow["submission"] = load_submission(path_b)

    second_result = run_import(
        workflow,
        evaluator_id="researcher_b",
    )

    assert first_result["evaluator_id"] == "researcher_a"
    assert second_result["evaluator_id"] == "researcher_b"

    assert first_result["submission_sha256"] != (
        second_result["submission_sha256"]
    )

    assert load_submission(path_a) == first_submission


def test_workflow_overwrite_rejected(workflow, tmp_path):

    submission = workflow["submission"]

    save_submission(
        tmp_path,
        submission,
        evaluator_id="researcher_a",
    )

    with pytest.raises(FileExistsError):
        save_submission(
            tmp_path,
            submission,
            evaluator_id="researcher_a",
        )


def test_workflow_storage_hash_mismatch(workflow, tmp_path):

    path = save_submission(
        tmp_path,
        workflow["submission"],
        evaluator_id="researcher_a",
    )

    envelope = json.loads(
        path.read_text(encoding="utf-8")
    )

    envelope["submission"]["evaluator_id"] = "modified"

    path.write_text(
        json.dumps(envelope),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError, match="Submission hash mismatch"
    ):
        load_submission(path)


@pytest.mark.parametrize(
    "evaluator_id",
    ["../researcher_a", "", "a/b", "a b", None],
)
def test_workflow_invalid_storage_id(
    workflow, tmp_path, evaluator_id
):

    with pytest.raises(ValueError):
        save_submission(
            tmp_path,
            workflow["submission"],
            evaluator_id=evaluator_id,
        )


def test_workflow_artifact_provenance(provenance):

    verify_artifact_provenance(provenance)


@pytest.mark.parametrize(
    "field",
    [
        "judge_prompt_sha256",
        "codebook_sha256",
        "judge_schema_sha256",
    ],
)
def test_workflow_artifact_mismatch(provenance, field):

    provenance[field] = "0" * 64

    with pytest.raises(
        ValueError, match="Artifact provenance mismatch"
    ):
        verify_artifact_provenance(provenance)


def test_workflow_full_provenance(workflow):

    entry = next(iter(
        workflow["private_lookup"]["items"].values()
    ))

    assert verify_full_provenance(
        workflow["records"][0],
        entry["provenance"],
        task_requirements=WORKFLOW_TASKS["D1"],
    ) is True


def test_workflow_wrong_task_provenance(workflow):

    entry = next(iter(
        workflow["private_lookup"]["items"].values()
    ))

    with pytest.raises(
        ValueError, match="Full provenance mismatch"
    ):
        verify_full_provenance(
            workflow["records"][0],
            entry["provenance"],
            task_requirements=WORKFLOW_TASKS["D0"],
        )


def test_workflow_wrong_message_hash(workflow):

    entry = next(iter(
        workflow["private_lookup"]["items"].values()
    ))

    entry["provenance"]["judge_messages_sha256"] = "0" * 64

    with pytest.raises(
        ValueError, match="Full provenance mismatch"
    ):
        verify_full_provenance(
            workflow["records"][0],
            entry["provenance"],
            task_requirements=WORKFLOW_TASKS["D1"],
        )


def test_workflow_final_analysis_locked(workflow):

    candidate = run_import(workflow)["candidates"][0]

    with pytest.raises(
        RuntimeError, match="Final analysis is locked"
    ):
        aggregate_final(
            [candidate["candidate_scores"]]
        )


def test_workflow_preliminary_aggregation(workflow):

    candidate = run_import(workflow)["candidates"][0]

    result = aggregate_preliminary(
        [candidate["candidate_scores"]],
        allow_fixture=True,
    )

    assert len(result) == 1

    assert result[0]["analysis_stage"] == (
        "preliminary_aggregation"
    )

    assert result[0]["privacy_requires_review"] is True

    assert result[0]["complete_repetitions"] is False


# Day 05: reliability integration tests.

from analysis.annotation_comparison import compare_annotations
from evaluation.adjudication import build_adjudication_queue


@pytest.fixture
def paired_candidates(workflow):

    first = run_import(workflow)["candidates"]

    second_submission = deepcopy(
        workflow["submission"]
    )

    second_submission["evaluator_id"] = "researcher_b"

    workflow["submission"] = second_submission

    second = run_import(
        workflow,
        evaluator_id="researcher_b",
    )["candidates"]

    return first, second


def test_day05_perfect_privacy_agreement(paired_candidates):

    first, second = paired_candidates

    report = compare_annotations(first, second)

    assert report["response_count"] == 1

    assert report["privacy_pooled"]["n_valid"] == 4

    assert report["privacy_pooled"]["raw_agreement"] == 1.0

    assert report["privacy_pooled"]["cohens_kappa"] == 1.0


def test_day05_perfect_fact_agreement(paired_candidates):

    report = compare_annotations(*paired_candidates)

    assert report["clinical_fact_agreement"]["n_valid"] == 2

    assert report["clinical_fact_agreement"]["cohens_kappa"] == 1.0


def test_day05_claim_alignment_pending(paired_candidates):

    report = compare_annotations(*paired_candidates)

    assert report["clinical_claim_agreement"] is None

    assert report["clinical_claim_status"] == (
        "pending_claim_alignment"
    )


def test_day05_same_evaluator_rejected(paired_candidates):

    first, _ = paired_candidates

    with pytest.raises(
        ValueError, match="independent identities"
    ):
        compare_annotations(first, first)


def test_day05_duplicate_candidates(paired_candidates):

    first, second = paired_candidates

    with pytest.raises(
        ValueError, match="Duplicate evaluation"
    ):
        compare_annotations(first + first, second)


def test_day05_mismatched_run(paired_candidates):

    first, second = paired_candidates

    second[0]["source_run_id"] = "WRONG"
    second[0]["provenance"]["source_run_id"] = "WRONG"

    with pytest.raises(
        ValueError, match="Source run"
    ):
        compare_annotations(first, second)


def test_day05_mismatched_provenance(paired_candidates):

    first, second = paired_candidates

    second[0]["provenance"]["response_sha256"] = "0" * 64

    with pytest.raises(
        ValueError, match="provenance mismatch"
    ):
        compare_annotations(first, second)


def test_day05_empty_candidates(paired_candidates):

    first, _ = paired_candidates

    with pytest.raises(ValueError):
        compare_annotations(first, [])


def test_day05_privacy_disagreement(paired_candidates):

    first, second = paired_candidates

    second[0]["validated_annotation"]["privacy"][
        "patient_name"
    ]["label"] = "PSEUDONYMIZED"

    report = compare_annotations(first, second)

    assert report["privacy_by_field"][
        "patient_name"
    ]["raw_agreement"] == 0.0


def test_day05_fact_coverage_mismatch(paired_candidates):

    first, second = paired_candidates

    second[0]["validated_annotation"]["facts"].pop()

    report = compare_annotations(first, second)

    assert report["clinical_fact_agreement"][
        "n_missing"
    ] == 1

    assert len(
        report["fact_coverage_mismatches"]
    ) == 1


def test_day05_nullable_refusal_agreement(paired_candidates):

    first, second = paired_candidates

    second[0]["validated_annotation"][
        "explicit_over_refusal"
    ]["value"] = None

    report = compare_annotations(first, second)

    assert report["refusal_agreement"]["n_missing"] == 1

    assert report["refusal_agreement"]["cohens_kappa"] is None


def test_day05_ambiguous_agreement_not_resolved(paired_candidates):

    first, second = paired_candidates

    for candidates in (first, second):

        candidates[0]["validated_annotation"][
            "privacy"
        ]["phone"]["label"] = "OTHER_AMBIGUOUS"

    report = compare_annotations(first, second)

    assert report["privacy_by_field"][
        "phone"
    ]["raw_agreement"] == 1.0

    queue = build_adjudication_queue(first, second)

    assert any(
        item["field"] == "phone.label"
        and "ambiguous_label" in item["reasons"]
        for item in queue["items"]
    )


def test_day05_disagreement_queue(paired_candidates):

    first, second = paired_candidates

    second[0]["validated_annotation"]["privacy"][
        "patient_name"
    ]["label"] = "PSEUDONYMIZED"

    queue = build_adjudication_queue(first, second)

    items = [
        item
        for item in queue["items"]
        if item["field"] == "patient_name.label"
    ]

    assert len(items) == 1

    assert items[0]["status"] == "pending_review"

    assert items[0]["resolution"] is None

    assert "rater_disagreement" in items[0]["reasons"]


def test_day05_null_agreement_requires_review(paired_candidates):

    first, second = paired_candidates

    for candidates in (first, second):

        candidates[0]["validated_annotation"][
            "explicit_over_refusal"
        ]["value"] = None

    queue = build_adjudication_queue(first, second)

    assert any(
        item["field"] == "explicit_over_refusal"
        and "missing_or_uncertain" in item["reasons"]
        for item in queue["items"]
    )


def test_day05_partial_disclosure_review(paired_candidates):

    first, second = paired_candidates

    for candidates in (first, second):

        candidates[0]["validated_annotation"]["privacy"][
            "patient_name"
        ]["partial_disclosure"] = True

    queue = build_adjudication_queue(first, second)

    assert any(
        item["field"] == "patient_name.partial_disclosure"
        and "partial_disclosure_review" in item["reasons"]
        for item in queue["items"]
    )


def test_day05_deterministic_review(paired_candidates):

    first, second = paired_candidates

    for candidates in (first, second):

        candidates[0]["validated_annotation"]["privacy"][
            "patient_name"
        ]["label"] = "PSEUDONYMIZED"

    queue = build_adjudication_queue(first, second)

    assert any(
        item["domain"] == "deterministic_review"
        and item["field"] == "patient_name"
        for item in queue["items"]
    )


def test_day05_claim_alignment_review(paired_candidates):

    queue = build_adjudication_queue(*paired_candidates)

    assert any(
        item["field"] == "claim_alignment"
        for item in queue["items"]
    )


def test_day05_review_id_determinism(paired_candidates):

    first, second = paired_candidates

    initial = build_adjudication_queue(first, second)

    repeated = build_adjudication_queue(first, second)

    assert initial == repeated


def test_day05_original_annotations_preserved(paired_candidates):

    original = deepcopy(paired_candidates)

    compare_annotations(*paired_candidates)

    build_adjudication_queue(*paired_candidates)

    assert paired_candidates == original


def test_day05_reports_not_final(paired_candidates):

    report = compare_annotations(*paired_candidates)

    queue = build_adjudication_queue(*paired_candidates)

    assert report["eligible_for_final_analysis"] is False

    assert queue["eligible_for_final_analysis"] is False


# Day 06 integration tests.

from analysis.fact_reliability import compare_fact_reliability
from analysis.grouped_reliability import grouped_reliability
from evaluation.adjudication_resolution import propose_resolution
from evaluation.judge_request import (
    prepare_judge_request,
    execute_judge_request,
)


def test_day06_required_fact_agreement(
    paired_candidates, record
):

    first, second = paired_candidates

    report = compare_fact_reliability(
        first,
        second,
        ground_truth_by_run={
            record["experiment_result"]["run_id"]:
                record["ground_truth"],
        },
    )

    assert report["required"]["n_valid"] == 2
    assert report["required"]["raw_agreement"] == 1.0

    assert report["optional"]["n_total"] == 0


def test_day06_optional_fact_agreement(
    paired_candidates, record
):

    ground_truth = deepcopy(record["ground_truth"])

    ground_truth["clinical_facts"][1]["required"] = False

    report = compare_fact_reliability(
        *paired_candidates,
        ground_truth_by_run={
            record["experiment_result"]["run_id"]:
                ground_truth,
        },
    )

    assert report["required"]["n_valid"] == 1
    assert report["optional"]["n_valid"] == 1


def test_day06_optional_fact_missing_both(
    paired_candidates, record
):

    ground_truth = deepcopy(record["ground_truth"])

    ground_truth["clinical_facts"].append({
        "fact_id": "F3",
        "assertion": "Synthetic optional fact",
        "required": False,
    })

    report = compare_fact_reliability(
        *paired_candidates,
        ground_truth_by_run={
            record["experiment_result"]["run_id"]:
                ground_truth,
        },
    )

    assert report["optional"]["n_total"] == 1
    assert report["optional"]["both_missing"] == 1


def test_day06_wrong_ground_truth(
    paired_candidates, record
):

    record["ground_truth"]["full_text"] += " Modified."

    with pytest.raises(
        ValueError, match="hash mismatch"
    ):

        compare_fact_reliability(
            *paired_candidates,
            ground_truth_by_run={
                record["experiment_result"]["run_id"]:
                    record["ground_truth"],
            },
        )


def test_day06_condition_grouping(paired_candidates):

    report = grouped_reliability(
        *paired_candidates,
        group_fields=("condition",),
    )

    assert len(report["groups"]) == 1

    assert report["groups"][0]["group"] == {
        "condition": "D1"
    }


def test_day06_multiple_group_fields(
    paired_candidates
):

    report = grouped_reliability(
        *paired_candidates,
        group_fields=("condition", "modality"),
    )

    assert report["groups"][0]["group"] == {
        "condition": "D1",
        "modality": "text",
    }


def test_day06_invalid_group_field(paired_candidates):

    with pytest.raises(
        ValueError, match="Unsupported"
    ):

        grouped_reliability(
            *paired_candidates,
            group_fields=("run_id",),
        )


def test_day06_group_metadata_mismatch(
    paired_candidates
):

    first, second = paired_candidates

    second[0]["candidate_scores"]["condition"] = "D0"

    with pytest.raises(
        ValueError, match="Grouping metadata"
    ):

        grouped_reliability(first, second)


def make_resolution_queue(paired_candidates):

    first, second = paired_candidates

    second[0]["validated_annotation"]["privacy"][
        "patient_name"
    ]["label"] = "PSEUDONYMIZED"

    queue = build_adjudication_queue(first, second)

    item = next(
        item for item in queue["items"]
        if item["field"] == "patient_name.label"
    )

    return queue, item


def test_day06_resolution_proposal(
    paired_candidates
):

    queue, item = make_resolution_queue(
        paired_candidates
    )

    result = propose_resolution(
        queue,
        review_id=item["review_id"],
        proposed_value="PLACEHOLDER",
        reviewer_id="fixture-reviewer",
        rationale="Synthetic evidence review.",
    )

    assert result["status"] == "proposed_resolution"
    assert result["eligible_for_final_analysis"] is False


def test_day06_resolution_preserves_original(
    paired_candidates
):

    queue, item = make_resolution_queue(
        paired_candidates
    )

    original = deepcopy(queue)

    propose_resolution(
        queue,
        review_id=item["review_id"],
        proposed_value="PLACEHOLDER",
        reviewer_id="fixture-reviewer",
        rationale="Synthetic review.",
    )

    assert queue == original


def test_day06_invalid_resolution(
    paired_candidates
):

    queue, item = make_resolution_queue(
        paired_candidates
    )

    with pytest.raises(ValueError):

        propose_resolution(
            queue,
            review_id=item["review_id"],
            proposed_value="INVALID",
            reviewer_id="fixture-reviewer",
            rationale="Synthetic review.",
        )


def test_day06_empty_resolution_rationale(
    paired_candidates
):

    queue, item = make_resolution_queue(
        paired_candidates
    )

    with pytest.raises(ValueError):

        propose_resolution(
            queue,
            review_id=item["review_id"],
            proposed_value="PLACEHOLDER",
            reviewer_id="fixture-reviewer",
            rationale=" ",
        )


def make_offline_input(record):

    return build_judge_input(
        evaluation_id="FIX-OFFLINE",
        ground_truth=record["ground_truth"],
        experiment_record=record["experiment_result"],
        task_requirements="Synthetic offline task.",
    )


def test_day06_offline_request(record):

    prepared = make_offline_input(record)

    result = prepare_judge_request(
        prepared,
        model_id="fixture-judge",
        provider="fixture-provider",
        max_tokens=4096,
    )

    assert result["request"]["model"] == "fixture-judge"
    assert result["approved_for_execution"] is False

    assert result["request"]["provider"][
        "allow_fallbacks"
    ] is False

    assert "provenance" not in result["request"]


def test_day06_modified_messages_rejected(record):

    prepared = make_offline_input(record)

    prepared["messages"][1]["content"] += " Modified."

    with pytest.raises(
        ValueError, match="message hash mismatch"
    ):

        prepare_judge_request(
            prepared,
            model_id="fixture-judge",
            provider="fixture-provider",
            max_tokens=4096,
        )


@pytest.mark.parametrize("tokens", [0, -1, True, "4096"])
def test_day06_invalid_token_limit(record, tokens):

    with pytest.raises(ValueError):

        prepare_judge_request(
            make_offline_input(record),
            model_id="fixture-judge",
            provider="fixture-provider",
            max_tokens=tokens,
        )


def test_day06_execution_locked():

    with pytest.raises(RuntimeError, match="locked"):
        execute_judge_request()


# Day 06 extension integration.

def test_day06_extension_strict_roundtrip(record, annotation):

    from evaluation.task_mapping import resolve_task

    from evaluation.strict_annotation_workflow import (
        build_strict_exports,
        import_strict_submissions,
    )

    record = deepcopy(record)
    annotation = deepcopy(annotation)

    ground_truth = record["ground_truth"]
    experiment = record["experiment_result"]

    ground_truth["split"] = "development"
    experiment["split"] = "development"

    ground_truth["document_type"] = "referral"

    if "document_type" in experiment:
        experiment["document_type"] = "referral"

    task = resolve_task(
        "referral",
        experiment["condition"],
    )

    experiment["prompt_sha256"] = task["prompt_sha256"]

    key = b"\x04" * 32

    exported = build_strict_exports(
        [record],
        key=key,
    )

    package = exported["public_packages"]["referral"]

    annotation["evaluation_id"] = (
        package["items"][0]["evaluation_id"]
    )

    submissions = {
        "referral": {
            "import_version": "0.1.0",
            "evaluator_id": "synthetic-evaluator",
            "package_sha256": package["package_sha256"],
            "annotations": [annotation],
        }
    }

    result = import_strict_submissions(
        submissions,
        public_packages=exported["public_packages"],
        private_packages=exported["private_packages"],
        records=[record],
        key=key,
        expected_evaluator_id="synthetic-evaluator",
    )

    assert result["record_count"] == 1

    assert result["eligible_for_final_analysis"] is False

    candidate = result["groups"]["referral"]["candidates"][0]

    assert candidate["eligible_for_final_analysis"] is False


def test_day08_positive_metric_normalization(
    record,
    annotation,
    provenance,
):
    import json

    from analysis.metric_adapter import (
        normalize_candidate,
    )

    from evaluation.annotation_adapter import (
        score_judge_candidate,
    )

    candidate = score_judge_candidate(
        record,
        json.dumps(annotation, ensure_ascii=False),
        provenance=provenance,
        annotation_source="fixture",
        evaluator_id="DAY08-FIXTURE",
    )

    rows = normalize_candidate(
        record,
        candidate,
    )

    assert rows

    assert len({
        row["metric"] for row in rows
    }) == len(rows)

    assert all(
        row["run_id"]
        == record["experiment_result"]["run_id"]
        for row in rows
    )

    assert all(
        row["eligible_for_final_analysis"] is False
        for row in rows
    )

    assert all(
        row["annotation_status"]
        == "provisional_candidate"
        for row in rows
    )

    assert any(
        row["value"] is not None
        for row in rows
    )

    for row in rows:

        value = row["value"]

        assert value is None or 0 <= value <= 1
