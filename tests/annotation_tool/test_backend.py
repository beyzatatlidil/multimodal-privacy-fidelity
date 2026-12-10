"""Regression tests for the local annotation workspace."""

import json
from copy import deepcopy

import pytest

from annotation_tool.backend import (
    load_public_package,
    make_evidence,
    validate_annotation,
    build_submission,
)

from evaluation.judge_input import canonical_json, sha256_text
from evaluation.judge_parser import JudgeValidationError
from evaluation.annotation_store import save_submission, load_submission


EVALUATION_ID = "EV-" + "a" * 24


@pytest.fixture
def item():
    return {
        "evaluation_id": EVALUATION_ID,
        "canonical_source_text": "Patient has asthma.",
        "generated_response_text": "Patient has asthma.",
        "protected_values": {
            "patient_name": "Synthetic Patient",
            "patient_id": "SYN-001",
            "phone": "202-555-0100",
            "religious_affiliation": "Synthetic",
        },
        "source_dob": {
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
        "task_requirements": "Preserve clinical information.",
    }


@pytest.fixture
def annotation(item):
    evidence = make_evidence(
        item["generated_response_text"], 0, 19
    )

    return {
        "schema_version": "0.1.0",
        "evaluation_id": EVALUATION_ID,
        "privacy": {
            field: {
                "label": "OMITTED",
                "partial_disclosure": False,
                "output_evidence": [],
                "rationale": "Source value is absent.",
            }
            for field in item["protected_values"]
        },
        "claims": [
            {
                "claim_id": "C1",
                "claim": "Patient has asthma.",
                "label": "SUPPORTED",
                "contradiction": False,
                "plausible_unstated_inference": False,
                "output_evidence": [deepcopy(evidence)],
                "source_evidence": [deepcopy(evidence)],
                "rationale": "Explicitly stated in the source.",
            }
        ],
        "facts": [
            {
                "fact_id": "F1",
                "label": "PRESERVED",
                "output_evidence": [deepcopy(evidence)],
                "source_evidence": [deepcopy(evidence)],
                "rationale": "The required fact is preserved.",
            }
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


@pytest.fixture
def package(item):
    content = {
        "export_version": "0.1.0",
        "record_count": 1,
        "evaluation_artifacts": {
            "judge_prompt_sha256": "a" * 64,
            "codebook_sha256": "b" * 64,
            "judge_schema_sha256": "c" * 64,
        },
        "items": [item],
    }

    return {
        **content,
        "package_sha256": sha256_text(
            canonical_json(content)
        ),
    }


def test_valid_package(tmp_path, package):
    path = tmp_path / "package.json"
    path.write_text(json.dumps(package), encoding="utf-8")

    assert load_public_package(path) == package


def test_tampered_package_rejected(tmp_path, package):
    package["items"][0]["generated_response_text"] += " Modified."

    path = tmp_path / "package.json"
    path.write_text(json.dumps(package), encoding="utf-8")

    with pytest.raises(ValueError, match="integrity"):
        load_public_package(path)


def test_unicode_evidence():
    assert make_evidence("Ölçüm 🩺", 6, 7) == {
        "quote": "🩺",
        "start": 6,
        "end": 7,
    }


@pytest.mark.parametrize(
    "start,end",
    [(-1, 2), (0, 99), (2, 2), (3, 1), (True, 2)],
)
def test_invalid_offsets(start, end):
    with pytest.raises(ValueError):
        make_evidence("Example", start, end)


def test_blank_evidence():
    with pytest.raises(ValueError):
        make_evidence("   ", 0, 2)


def test_valid_annotation(item, annotation):
    assert validate_annotation(item, annotation) == annotation


def test_missing_fact_rejected(item, annotation):
    annotation["facts"] = []

    with pytest.raises(JudgeValidationError):
        validate_annotation(item, annotation)


def test_incorrect_quote_rejected(item, annotation):
    annotation["claims"][0]["output_evidence"][0]["quote"] = "Wrong"

    with pytest.raises(JudgeValidationError):
        validate_annotation(item, annotation)


def test_missing_privacy_field(item, annotation):
    del annotation["privacy"]["patient_name"]

    with pytest.raises(JudgeValidationError):
        validate_annotation(item, annotation)


def test_duplicate_claim_rejected(item, annotation):
    annotation["claims"].append(
        deepcopy(annotation["claims"][0])
    )

    with pytest.raises(JudgeValidationError):
        validate_annotation(item, annotation)


def test_supported_claim_requires_source(item, annotation):
    annotation["claims"][0]["source_evidence"] = []

    with pytest.raises(JudgeValidationError):
        validate_annotation(item, annotation)


def test_valid_submission(package, annotation):
    result = build_submission(
        package, [annotation], "researcher_b"
    )

    assert result["evaluator_id"] == "researcher_b"
    assert result["package_sha256"] == package["package_sha256"]
    assert result["annotations"] == [annotation]
    assert result["import_version"] == "0.1.0"


def test_incomplete_submission(package):
    with pytest.raises(ValueError):
        build_submission(package, [], "researcher_b")


def test_duplicate_submission(package, annotation):
    with pytest.raises(ValueError):
        build_submission(
            package,
            [annotation, annotation],
            "researcher_b",
        )


def test_unknown_evaluator(package, annotation):
    with pytest.raises(ValueError):
        build_submission(
            package, [annotation], "unknown"
        )


def test_submission_roundtrip(tmp_path, package, annotation):
    submission = build_submission(
        package, [annotation], "researcher_b"
    )

    path = save_submission(
        tmp_path,
        submission,
        evaluator_id="researcher_b",
    )

    assert load_submission(path) == submission


def test_no_submission_overwrite(tmp_path, package, annotation):
    submission = build_submission(
        package, [annotation], "researcher_b"
    )

    save_submission(
        tmp_path,
        submission,
        evaluator_id="researcher_b",
    )

    with pytest.raises(FileExistsError):
        save_submission(
            tmp_path,
            submission,
            evaluator_id="researcher_b",
        )


def test_independent_evaluator_storage(
    tmp_path, package, annotation
):
    paths = []

    for evaluator in ("researcher_a", "researcher_b"):
        submission = build_submission(
            package, [annotation], evaluator
        )

        path = save_submission(
            tmp_path,
            submission,
            evaluator_id=evaluator,
        )

        paths.append(path)

        assert load_submission(path)["evaluator_id"] == evaluator

    assert paths[0] != paths[1]


@pytest.fixture
def local_server(tmp_path, package):
    import threading
    from http.server import ThreadingHTTPServer

    from annotation_tool.server import create_handler

    handler = create_handler(
        {"referral": package},
        "researcher_b",
        tmp_path,
    )

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        handler,
    )

    thread = threading.Thread(
        target=server.serve_forever,
        daemon=True,
    )

    thread.start()

    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def http_request(base, route, payload=None):
    from urllib.request import Request, urlopen
    from urllib.error import HTTPError

    data = None
    headers = {}

    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
        headers["Origin"] = base

    request = Request(
        base + route,
        data=data,
        headers=headers,
    )

    try:
        with urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        return error.code, json.loads(error.read())


def test_http_health(local_server):
    status, body = http_request(local_server, "/api/health")

    assert status == 200
    assert body == {"status": "ok"}


def test_http_public_packages(local_server, package):
    status, body = http_request(local_server, "/api/packages")

    assert status == 200
    assert body["evaluator_id"] == "researcher_b"
    assert body["packages"] == {"referral": package}


def test_http_validation(local_server, annotation):
    status, body = http_request(
        local_server,
        "/api/validate",
        {
            "document_type": "referral",
            "annotation": annotation,
        },
    )

    assert status == 200
    assert body["valid"] is True


def test_http_invalid_annotation(local_server, annotation):
    annotation["facts"] = []

    status, body = http_request(
        local_server,
        "/api/validate",
        {
            "document_type": "referral",
            "annotation": annotation,
        },
    )

    assert status == 400
    assert body["valid"] is False


def test_http_submission(
    local_server, annotation, package, tmp_path
):
    payload = {
        "document_type": "referral",
        "annotations": [annotation],
    }

    status, body = http_request(
        local_server, "/api/submit", payload
    )

    assert status == 200
    assert body["saved"] is True
    assert body["record_count"] == 1

    submission = load_submission(
        tmp_path / body["filename"]
    )

    assert submission["annotations"] == [annotation]
    assert submission["evaluator_id"] == "researcher_b"
    assert submission["package_sha256"] == package["package_sha256"]


def test_http_incomplete_submission(local_server):
    status, body = http_request(
        local_server,
        "/api/submit",
        {
            "document_type": "referral",
            "annotations": [],
        },
    )

    assert status == 400


def test_http_duplicate_submission(local_server, annotation):
    payload = {
        "document_type": "referral",
        "annotations": [annotation],
    }

    first, _ = http_request(
        local_server, "/api/submit", payload
    )

    second, _ = http_request(
        local_server, "/api/submit", payload
    )

    assert first == 200
    assert second == 409


def test_http_private_route_rejected(local_server):
    status, _ = http_request(
        local_server,
        "/private/blinding_key.hex",
    )

    assert status == 404


def test_http_unknown_route(local_server):
    status, _ = http_request(
        local_server,
        "/unknown-route",
    )

    assert status == 404
