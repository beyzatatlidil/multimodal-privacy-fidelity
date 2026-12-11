import json
from pathlib import Path

from evaluation.judge_request import prepare_judge_request
from evaluation.judge_structured_output import add_structured_output
from evaluation.judge_gemini_client import build_gemini_request, MODEL
from evaluation.judge_input import canonical_json, sha256_text

root = Path.home() / "Projects/Backups/Thesis_Daily_Reports"

source = root / "DAY_09_ANNOTATION/private/strict_packages.json"
destination = root / "DAY_13_BATCH"

destination.mkdir(parents=True, exist_ok=True, mode=0o700)

packages = json.loads(source.read_text())
requests = []

for group, package in packages.items():
    for eid, binding in package["strict_bindings"].items():
        candidate = prepare_judge_request(
            binding["prepared_input"],
            model_id=MODEL,
            provider="google-ai-studio",
            temperature=0,
            max_tokens=8192,
        )

        candidate = add_structured_output(candidate)
        payload = build_gemini_request(candidate["request"])

        requests.append({
            "evaluation_id": eid,
            "document_type": group,
            "payload": payload,
            "payload_sha256": sha256_text(
                canonical_json(payload)
            ),
            "provenance": candidate["provenance"],
        })

ids = [r["evaluation_id"] for r in requests]

assert len(ids) == len(set(ids))
assert len(requests) == 36

manifest = {
    "model": MODEL,
    "record_count": len(requests),
    "split": "development",
    "approved_for_execution": False,
    "eligible_for_final_analysis": False,
    "requests": requests,
}

path = destination / "gemini_batch_manifest.json"

with path.open("x") as f:
    path.chmod(0o600)
    json.dump(manifest, f, indent=2, ensure_ascii=False)

print("PASS: 36 Gemini requests prepared")
print("API calls: 0")
print("Output:", path)
