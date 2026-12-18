import json
import hmac
import hashlib

from pathlib import Path
from collections import defaultdict
from datetime import datetime

from evaluation.data_loader import load_dataset
from evaluation.record_selection import select_valid_attempts
from evaluation.label_metric_guard import identify_metric_issues
from analysis.metric_adapter import METRICS

root = Path.home() / "Projects/Backups/Thesis_Daily_Reports/DAY_15_CONFIRMATORY"

run = root / "openrouter_run/confirmatory"

records = load_dataset(
    root / "ground_truth.jsonl",
    root / "results.jsonl"
)

selected, audit = select_valid_attempts(records)

key = bytes.fromhex(
    (root / "evaluation_key.hex").read_text().strip()
)

coverage = defaultdict(
    lambda: {"expected": 0, "flagged": 0, "not_flagged_by_guard": 0}
)

matched = 0

for record in selected:

    exp = record["experiment_result"]

    eid = "EV-" + hmac.new(
        key,
        exp["run_id"].encode(),
        hashlib.sha256
    ).hexdigest()[:24]

    path = run / "results" / f"{eid}.json"

    if not path.exists():
        continue

    matched += 1

    annotation = json.loads(path.read_text())["annotation"]

    issues = identify_metric_issues(annotation)

    scope = (
        "robustness"
        if exp["image_quality"] == "degraded"
        else "core"
    )

    condition = exp["condition"]

    for metric in METRICS[condition]:

        row = coverage[f"{scope}|{condition}|{metric}"]
        row["expected"] += 1

        if metric in issues:
            row["flagged"] += 1
        else:
            row["not_flagged_by_guard"] += 1

assert matched == 2016

report = {
    "records_audited": matched,
    "metric_coverage": dict(coverage),
    "metric_values_calculated": False,
    "original_records_modified": 0,
    "api_calls": 0,
    "eligible_for_final_analysis": False
}

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

path = run / f"metric_coverage_audit_{stamp}.json"

with path.open("x") as f:
    json.dump(report, f, indent=2)

print(json.dumps(report, indent=2))
