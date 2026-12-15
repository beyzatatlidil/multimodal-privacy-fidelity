import json
import hmac
import hashlib
import secrets
from pathlib import Path
from collections import Counter

from evaluation.data_loader import load_dataset
from evaluation.record_selection import select_valid_attempts
from evaluation.task_mapping import resolve_record_task
from evaluation.judge_input import (
    build_judge_input,
    canonical_json,
    sha256_text,
)
from evaluation.judge_request import prepare_judge_request
from evaluation.judge_structured_output import add_structured_output
from evaluation.judge_gemini_client import build_gemini_request, MODEL

root = (
    Path.home()
    / "Projects/Backups/Thesis_Daily_Reports"
    / "DAY_15_CONFIRMATORY"
)

records = load_dataset(
    root / "ground_truth.jsonl",
    root / "results.jsonl",
)

selected, audit = select_valid_attempts(records)

key_path = root / "evaluation_key.hex"

if not key_path.exists():
    with key_path.open("x") as f:
        key_path.chmod(0o600)
        f.write(secrets.token_hex(32))

key = bytes.fromhex(key_path.read_text().strip())
requests = []

for record in selected:
    exp = record["experiment_result"]
    gt = record["ground_truth"]

    if exp["split"] != "confirmatory":
        raise ValueError("Unexpected split")

    if exp["condition"] not in ("D0", "D1"):
        continue

    task = resolve_record_task(record)

    eid = "EV-" + hmac.new(
        key,
        exp["run_id"].encode(),
        hashlib.sha256,
    ).hexdigest()[:24]

    prepared = build_judge_input(
        evaluation_id=eid,
        ground_truth=gt,
        experiment_record=exp,
        task_requirements=task["instruction"],
    )

    candidate = prepare_judge_request(
        prepared,
        model_id=MODEL,
        provider="google-ai-studio",
        temperature=0,
        max_tokens=8192,
    )

    candidate = add_structured_output(candidate)
    payload = build_gemini_request(candidate["request"])

    requests.append({
        "evaluation_id": eid,
        "document_type": gt["document_type"],
        "payload": payload,
        "payload_sha256": sha256_text(
            canonical_json(payload)
        ),
        "ground_truth_sha256": sha256_text(
            canonical_json(gt)
        ),
        "experiment_record_sha256": sha256_text(
            canonical_json(exp)
        ),
        "experiment_prompt_sha256": task["prompt_sha256"],
        "provenance": candidate["provenance"],
    })

ids = [r["evaluation_id"] for r in requests]
assert len(ids) == len(set(ids))

manifest = {
    "model": MODEL,
    "split": "confirmatory",
    "source_commit": (
        root / "source_commit.txt"
    ).read_text().strip(),
    "record_count": len(requests),
    "approved_for_execution": False,
    "eligible_for_final_analysis": False,
    "requests": requests,
}

path = root / "gemini_batch_manifest.json"

with path.open("x") as f:
    path.chmod(0o600)
    json.dump(manifest, f, indent=2, ensure_ascii=False)

print("PASS: Confirmatory requests prepared")
print("Model:", MODEL)
print("Total requests:", len(requests))
print("Document types:", dict(Counter(
    r["document_type"] for r in requests
)))
print("Unique IDs:", len(set(ids)))
print("API calls: 0")
print("Output:", path)
