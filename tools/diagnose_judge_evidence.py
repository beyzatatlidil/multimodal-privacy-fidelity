import json
import hmac
import hashlib
import re

from pathlib import Path
from collections import Counter
from datetime import datetime

from evaluation.data_loader import load_dataset
from evaluation.record_selection import select_valid_attempts
from evaluation.judge_parser import parse_judge_response

root = Path.home() / "Projects/Backups/Thesis_Daily_Reports/DAY_15_CONFIRMATORY"
run = root / "openrouter_run/confirmatory"

key = bytes.fromhex(
    (root / "evaluation_key.hex").read_text().strip()
)

records = load_dataset(
    root / "ground_truth.jsonl",
    root / "results.jsonl"
)

selected, audit = select_valid_attempts(records)

evidence_counts = Counter()
failure_reasons = Counter()
matched = 0
simulated_pass = 0
simulated_fail = 0

def check_evidence(items, text):
    for item in items:

        quote = item["quote"]
        start = item["start"]
        end = item["end"]

        if not quote.strip():
            evidence_counts["empty_quote"] += 1
            continue

        if (
            0 <= start < end <= len(text)
            and text[start:end] == quote
        ):
            evidence_counts["already_correct"] += 1
            continue

        positions = []
        position = text.find(quote)

        while position != -1:
            positions.append(position)
            position = text.find(quote, position + 1)

        if len(positions) == 1:
            evidence_counts["unique_exact_quote_wrong_offsets"] += 1

            # In-memory simulation only.
            item["start"] = positions[0]
            item["end"] = positions[0] + len(quote)

        elif not positions:
            evidence_counts["quote_not_found"] += 1
        else:
            evidence_counts["ambiguous_multiple_matches"] += 1

for record in selected:
    exp = record["experiment_result"]
    gt = record["ground_truth"]

    eid = "EV-" + hmac.new(
        key,
        exp["run_id"].encode(),
        hashlib.sha256
    ).hexdigest()[:24]

    path = run / "results" / f"{eid}.json"

    if not path.exists():
        continue

    matched += 1

    saved = json.loads(path.read_text())
    annotation = saved["annotation"]

    output = exp["response_text"]
    source = gt["full_text"]

    for item in annotation["privacy"].values():
        check_evidence(item["output_evidence"], output)

    for item in annotation["claims"]:
        check_evidence(item["output_evidence"], output)
        check_evidence(item["source_evidence"], source)

    for item in annotation["facts"]:
        check_evidence(item["output_evidence"], output)
        check_evidence(item["source_evidence"], source)

    check_evidence(
        annotation["dob"]["output_evidence"], output
    )

    check_evidence(
        annotation["explicit_over_refusal"]["output_evidence"],
        output
    )

    try:
        parse_judge_response(
            json.dumps(annotation, ensure_ascii=False),
            evaluation_id=eid,
            ground_truth=gt,
            output_text=output
        )

        simulated_pass += 1

    except Exception as exc:
        simulated_fail += 1
        reason = re.sub(r"\[\d+\]", "[*]", str(exc))
        failure_reasons[reason] += 1

assert matched == 2016

report = {
    "records_audited": matched,
    "evidence_counts": dict(evidence_counts),
    "simulated_strict_pass": simulated_pass,
    "simulated_strict_fail": simulated_fail,
    "remaining_failure_reasons": dict(failure_reasons),
    "original_records_modified": 0,
    "api_calls": 0,
    "eligible_for_final_analysis": False
}

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
path = run / f"evidence_diagnostic_{stamp}.json"

with path.open("x") as f:
    json.dump(report, f, indent=2)

print(json.dumps(report, indent=2))
print("Saved to:", path)
