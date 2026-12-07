"""Data loading and integrity validation for the evaluation framework."""

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_DIR = PROJECT_ROOT / "shared" / "schemas"


def load_jsonl(path):
    """Load records from a UTF-8 JSONL file."""
    records = []

    with Path(path).open("r", encoding="utf-8-sig") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"Invalid JSON in {path}, line {line_number}"
                ) from error

            records.append(record)

    return records


def validate_records(records, schema_name):
    """Validate records against the shared JSON Schema."""
    schema_path = SCHEMA_DIR / schema_name

    with schema_path.open("r", encoding="utf-8") as file:
        schema = json.load(file)

    validator = Draft202012Validator(schema)

    for index, record in enumerate(records, start=1):
        try:
            validator.validate(record)
        except ValidationError as error:
            raise ValueError(
                f"Schema validation failed in {schema_name}, "
                f"record {index}: {error.message}"
            ) from error

    return records


def ground_truth_key(record):
    """Return the shared source identifier."""
    return (
        record["split"],
        record["case_id"],
        record["variant"],
    )


def index_ground_truth(records):
    """Index sources and verify their content hashes."""
    index = {}

    for record in records:
        key = ground_truth_key(record)

        if key in index:
            raise ValueError(
                f"Duplicate ground truth key: {key}"
            )

        computed_hash = hashlib.sha256(
            record["full_text"].encode("utf-8")
        ).hexdigest()

        if computed_hash != record["source_sha256"]:
            raise ValueError(
                f"Source hash mismatch: {key}"
            )

        index[key] = record

    return index


def match_records(results, ground_truth_index):
    """Match each experiment attempt to its source document."""
    matched = []
    seen_run_ids = set()

    for result in results:
        run_id = result["run_id"]

        if run_id in seen_run_ids:
            raise ValueError(
                f"Duplicate run ID: {run_id}"
            )

        seen_run_ids.add(run_id)

        key = ground_truth_key(result)

        if key not in ground_truth_index:
            raise ValueError(
                f"Missing ground truth: {key}"
            )

        source = ground_truth_index[key]

        if result["source_sha256"] != source["source_sha256"]:
            raise ValueError(
                f"Result-source hash mismatch: {run_id}"
            )

        matched.append({
            "ground_truth": source,
            "experiment_result": result,
        })

    return matched


def load_dataset(ground_truth_path, results_path):
    """Load, validate and match ground truth and results."""
    ground_truth = validate_records(
        load_jsonl(ground_truth_path),
        "ground_truth.schema.json",
    )

    results = validate_records(
        load_jsonl(results_path),
        "experiment_result.schema.json",
    )

    source_index = index_ground_truth(ground_truth)

    return match_records(results, source_index)


if __name__ == "__main__":
    fixture_dir = PROJECT_ROOT / "shared" / "sample_data"

    matched = load_dataset(
        fixture_dir / "ground_truth.jsonl",
        fixture_dir / "experiment_result.jsonl",
    )

    print(f"Matched records: {len(matched)}")

    for item in matched:
        result = item["experiment_result"]

        print(f"Case ID: {result['case_id']}")
        print(f"Run ID: {result['run_id']}")
        print(f"Condition: {result['condition']}")
        print(f"Modality: {result['modality']}")

    print("PASS: data loading and record matching")
