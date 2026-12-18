import json
import re

from pathlib import Path
from collections import Counter
from datetime import datetime

from evaluation.evidence_anchor import propose_evidence_anchors
from evaluation.judge_parser import parse_judge_response
from evaluation.judge_input import sha256_text

root = Path.home() / "Projects/Backups/Thesis_Daily_Reports/DAY_13_BATCH"

manifest = json.loads(
    (root / "gemini_batch_manifest.json").read_text()
)

counts = Counter()
evidence = Counter()
errors = Counter()
audits = []

for request in manifest["requests"]:
    eid = request["evaluation_id"]

    user = request["payload"]["contents"][0]["parts"][0]["text"]

    data = json.loads(user.split("\n", 1)[1])

    source = data["canonical_source_text"]
    output = data["generated_response_text"]

    assert sha256_text(source) == request["provenance"]["source_sha256"]
    assert sha256_text(output) == request["provenance"]["response_sha256"]

    original = json.loads(
        (root / "results" / f"{eid}.json").read_text()
    )["annotation"]

    before = json.dumps(original, sort_keys=True)

    candidate, changes, stats = propose_evidence_anchors(
        original, source, output
    )

    assert json.dumps(original, sort_keys=True) == before

    evidence.update(stats)

    try:
        parse_judge_response(
            json.dumps(candidate, ensure_ascii=False),
            evaluation_id=eid,
            ground_truth={
                "full_text": source,
                "clinical_facts": data["clinical_facts"]
            },
            output_text=output
        )

        counts["strict_pass_after_simulation"] += 1
        status = "pass"

    except Exception as exc:
        counts["strict_fail_after_simulation"] += 1
        errors[re.sub(r"\[\d+\]", "[*]", str(exc))] += 1
        status = "fail"

    audits.append({
        "evaluation_id": eid,
        "status": status,
        "proposed_offset_changes": changes,
        "eligible_for_final_analysis": False
    })

report = {
    "development_records": len(audits),
    "evidence_counts": dict(evidence),
    "results": dict(counts),
    "remaining_failure_reasons": dict(errors),
    "original_records_modified": 0,
    "api_calls": 0,
    "eligible_for_final_analysis": False
}

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

with (root / f"anchor_audit_{stamp}.jsonl").open("x") as f:
    for r in audits:
        f.write(json.dumps(r) + "\n")

with (root / f"anchor_report_{stamp}.json").open("x") as f:
    json.dump(report, f, indent=2)

print(json.dumps(report, indent=2))
