import os
import re
import json
import hmac
import hashlib

from pathlib import Path
from collections import Counter
from datetime import datetime

from evaluation.data_loader import load_dataset
from evaluation.record_selection import select_valid_attempts
from evaluation.annotation_adapter import score_judge_candidate

os.umask(0o077)

ROOT = Path.home() / "Projects/Backups/Thesis_Daily_Reports/DAY_15_CONFIRMATORY"

RUN = ROOT / "openrouter_run/confirmatory"

manifest = json.loads(
    (ROOT / "openrouter_preflight/verified_manifest_20261218_184820.json")
    .read_text()
)

requests = {
    r["evaluation_id"]: r
    for r in manifest["requests"]
}

assert len(requests) == 2016

dataset = load_dataset(
    ROOT / "ground_truth.jsonl",
    ROOT / "results.jsonl"
)

selected, selection_audit = select_valid_attempts(dataset)

key = bytes.fromhex(
    (ROOT / "evaluation_key.hex").read_text().strip()
)

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

out = RUN / f"candidate_audit_{stamp}"
out.mkdir()

errors = Counter()
matched = set()
valid = 0
failed = 0

with (out / "candidate_scores.jsonl").open("x") as passed_file, \
     (out / "strict_validation_failures.jsonl").open("x") as failed_file:

    for record in selected:
        exp = record["experiment_result"]

        eid = "EV-" + hmac.new(
            key,
            exp["run_id"].encode(),
            hashlib.sha256
        ).hexdigest()[:24]

        if eid not in requests:
            continue

        assert eid not in matched
        matched.add(eid)

        saved = json.loads(
            (RUN / "results" / f"{eid}.json").read_text()
        )

        raw_text = saved["raw_response"]["choices"][0]["message"]["content"]

        try:
            candidate = score_judge_candidate(
                record,
                raw_text,
                provenance=requests[eid]["provenance"],
                annotation_source="judge",
                evaluator_id="google/gemini-3.5-flash-lite"
            )

            assert candidate["eligible_for_final_analysis"] is False

            passed_file.write(
                json.dumps(candidate, ensure_ascii=False) + "\n"
            )

            valid += 1

        except Exception as exc:
            reason = re.sub(r"\[\d+\]", "[*]", str(exc))
            errors[f"{type(exc).__name__}: {reason}"] += 1

            failed_file.write(json.dumps({
                "evaluation_id": eid,
                "run_id": exp["run_id"],
                "error_type": type(exc).__name__,
                "error": str(exc),
                "eligible_for_final_analysis": False
            }, ensure_ascii=False) + "\n")

            failed += 1

        if len(matched) % 200 == 0:
            print(
                f"Audited {len(matched)}/2016 | "
                f"Strict valid: {valid} | Failed: {failed}",
                flush=True
            )

assert len(matched) == 2016
assert valid + failed == 2016

report = {
    "total_audited": len(matched),
    "strict_validation_passed": valid,
    "strict_validation_failed": failed,
    "failure_reasons": dict(errors),
    "eligible_for_final_analysis": False,
    "api_calls": 0
}

(out / "candidate_audit_report.json").write_text(
    json.dumps(report, indent=2)
)

print(json.dumps(report, indent=2))
print("Saved to:", out)
