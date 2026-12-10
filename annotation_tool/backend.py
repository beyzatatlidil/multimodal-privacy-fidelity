"""Validate blinded annotation packages and submissions."""

import json
import re
from pathlib import Path

from evaluation.annotation_export import PUBLIC_FIELDS
from evaluation.judge_input import canonical_json, sha256_text
from evaluation.judge_parser import parse_judge_response
from evaluation.blinding import is_valid_evaluation_id


def load_public_package(path):
    package = json.loads(
        Path(path).read_text(encoding="utf-8")
    )

    expected_fields = {
        "export_version",
        "record_count",
        "evaluation_artifacts",
        "items",
        "package_sha256",
    }

    if set(package) != expected_fields:
        raise ValueError("Invalid public package fields")

    if package["export_version"] != "0.1.0":
        raise ValueError("Unsupported export version")

    content = {
        k: v for k, v in package.items()
        if k != "package_sha256"
    }

    if sha256_text(canonical_json(content)) != package["package_sha256"]:
        raise ValueError("Package integrity mismatch")

    items = package["items"]

    if not isinstance(items, list) or not items:
        raise ValueError("Invalid package items")

    if package["record_count"] != len(items):
        raise ValueError("Package record count mismatch")

    seen = set()

    for item in items:
        if set(item) != PUBLIC_FIELDS:
            raise ValueError("Unexpected public item fields")

        evaluation_id = item["evaluation_id"]

        if not is_valid_evaluation_id(evaluation_id):
            raise ValueError("Invalid evaluation ID")

        if evaluation_id in seen:
            raise ValueError("Duplicate evaluation ID")

        seen.add(evaluation_id)

    return package


def make_evidence(text, start, end):
    if not isinstance(text, str):
        raise TypeError("Evidence source must be text")

    if type(start) is not int or type(end) is not int:
        raise ValueError("Offsets must be integers")

    if not 0 <= start < end <= len(text):
        raise ValueError("Invalid evidence offsets")

    quote = text[start:end]

    if not quote.strip():
        raise ValueError("Evidence cannot be blank")

    return {
        "quote": quote,
        "start": start,
        "end": end,
    }


def validate_annotation(item, annotation):
    return parse_judge_response(
        canonical_json(annotation),
        evaluation_id=item["evaluation_id"],
        ground_truth={
            "full_text": item["canonical_source_text"],
            "clinical_facts": item["clinical_facts"],
        },
        output_text=item["generated_response_text"],
    )


def build_submission(package, annotations, evaluator_id):
    if evaluator_id not in {
        "researcher_a",
        "researcher_b",
    }:
        raise ValueError("Invalid evaluator ID")

    if not isinstance(annotations, list):
        raise TypeError("Annotations must be a list")

    indexed = {}

    for annotation in annotations:
        evaluation_id = annotation["evaluation_id"]

        if evaluation_id in indexed:
            raise ValueError("Duplicate annotation")

        indexed[evaluation_id] = annotation

    expected = {
        item["evaluation_id"]
        for item in package["items"]
    }

    if set(indexed) != expected:
        raise ValueError("Incomplete or unknown annotations")

    validated = [
        validate_annotation(
            item,
            indexed[item["evaluation_id"]]
        )
        for item in package["items"]
    ]

    return {
        "import_version": "0.1.0",
        "evaluator_id": evaluator_id,
        "package_sha256": package["package_sha256"],
        "annotations": validated,
    }
