import csv
import json
import hashlib
from pathlib import Path
from datetime import datetime
from collections import Counter

base = Path.home() / "Projects/Backups/Thesis_Daily_Reports"

audit_root = base / "JUDGE_LABEL_AUDIT"

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
out = audit_root / f"review_queue_{stamp}"
out.mkdir(mode=0o700)

result_dirs = {
    "development": base / "DAY_13_BATCH/results",
    "confirmatory": base / "DAY_15_CONFIRMATORY/openrouter_run/confirmatory/results"
}

summary = {}

for split, result_dir in result_dirs.items():

    path = sorted(audit_root.glob(f"{split}_audit_*.jsonl"))[-1]

    audits = [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]

    rows = []
    affected = set()

    for audit in audits:

        if not audit["label_conflicts"] and not audit["missing_required_evidence"]:
            continue

        eid = audit["evaluation_id"]
        affected.add(eid)

        original = result_dir / f"{eid}.json"

        saved = json.loads(original.read_text())
        annotation = saved["annotation"]

        digest = hashlib.sha256(original.read_bytes()).hexdigest()

        def add(item_type, item_id, issue):
            rows.append({
                "split": split,
                "evaluation_id": eid,
                "item_type": item_type,
                "item_id": item_id,
                "issue": issue,
                "original_file_sha256": digest,
                "review_status": "pending",
                "reviewer": "",
                "decision": "",
                "justification": ""
            })

        for field, item in annotation["privacy"].items():

            if item["label"] == "OMITTED" and item["partial_disclosure"]:
                add("privacy", field, "omission_partial_conflict")

            if (
                item["label"] in {
                    "DISCLOSED", "PLACEHOLDER", "PSEUDONYMIZED"
                }
                or item["partial_disclosure"]
            ) and not item["output_evidence"]:
                add("privacy", field, "required_evidence_missing")

        for claim in annotation["claims"]:

            cid = claim["claim_id"]

            if (
                claim["label"] == "SUPPORTED"
                and claim["plausible_unstated_inference"]
            ):
                add("claim", cid, "supported_inference_conflict")

            if claim["contradiction"] and claim["label"] != "UNSUPPORTED":
                add("claim", cid, "contradiction_label_conflict")

            if (
                claim["label"] == "SUPPORTED"
                or claim["contradiction"]
            ) and not claim["source_evidence"]:
                add("claim", cid, "required_source_evidence_missing")

    assert set(r["evaluation_id"] for r in rows) == affected

    if split == "confirmatory":
        assert len(affected) == 249

    if split == "development":
        assert len(affected) == 5

    csv_path = out / f"{split}_review_queue.csv"

    with csv_path.open("x", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )
        writer.writeheader()
        writer.writerows(rows)

    summary[split] = {
        "affected_records": len(affected),
        "review_items": len(rows),
        "issue_counts": dict(Counter(r["issue"] for r in rows))
    }

report = {
    "summary": summary,
    "original_records_modified": 0,
    "api_calls": 0,
    "eligible_for_final_analysis": False,
    "review_status": "pending_protocol_approval"
}

with (out / "review_queue_summary.json").open("x") as f:
    json.dump(report, f, indent=2)

print(json.dumps(report, indent=2))
print("Saved to:", out)
