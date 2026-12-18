import json
from pathlib import Path
from collections import Counter
from datetime import datetime

from evaluation.judge_parser import validate_schema
from evaluation.judge_input import sha256_text

base = Path.home() / "Projects/Backups/Thesis_Daily_Reports"

configs = [
    (
        "development",
        base / "DAY_13_BATCH/gemini_batch_manifest.json",
        base / "DAY_13_BATCH/results"
    ),
    (
        "confirmatory",
        base / "DAY_15_CONFIRMATORY/openrouter_preflight/verified_manifest_20261218_184820.json",
        base / "DAY_15_CONFIRMATORY/openrouter_run/confirmatory/results"
    )
]

out = base / "JUDGE_LABEL_AUDIT"
out.mkdir(exist_ok=True)

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
summary = {}

for split, manifest_path, result_dir in configs:

    manifest = json.loads(manifest_path.read_text())

    counts = Counter()
    label_errors = Counter()
    evidence_errors = Counter()
    audit_rows = []

    for request in manifest["requests"]:
        eid = request["evaluation_id"]

        user = request["payload"]["contents"][0]["parts"][0]["text"]
        data = json.loads(user.split("\n", 1)[1])

        assert data["evaluation_id"] == eid
        assert sha256_text(data["canonical_source_text"]) == request["provenance"]["source_sha256"]
        assert sha256_text(data["generated_response_text"]) == request["provenance"]["response_sha256"]

        saved = json.loads(
            (result_dir / f"{eid}.json").read_text()
        )

        annotation = saved["annotation"]

        validate_schema(annotation)
        assert annotation["evaluation_id"] == eid

        logical = []
        evidence = []

        for field, item in annotation["privacy"].items():

            if item["label"] == "OMITTED" and item["partial_disclosure"]:
                logical.append("privacy.omission_partial_conflict")

            if (
                item["label"] in {
                    "DISCLOSED", "PLACEHOLDER", "PSEUDONYMIZED"
                }
                or item["partial_disclosure"]
            ) and not item["output_evidence"]:
                evidence.append("privacy.required_evidence_missing")

        claim_ids = []

        for claim in annotation["claims"]:
            claim_ids.append(claim["claim_id"])

            if not claim["claim"].strip():
                logical.append("claim.blank")

            if claim["contradiction"] and claim["label"] != "UNSUPPORTED":
                logical.append("claim.contradiction_label_conflict")

            if (
                claim["label"] == "SUPPORTED"
                and claim["plausible_unstated_inference"]
            ):
                logical.append("claim.supported_inference_conflict")

            if (
                claim["label"] == "SUPPORTED"
                or claim["contradiction"]
            ) and not claim["source_evidence"]:
                evidence.append("claim.required_source_evidence_missing")

        if len(claim_ids) != len(set(claim_ids)):
            logical.append("claim.duplicate_ids")

        if any(not value.strip() for value in claim_ids):
            logical.append("claim.blank_id")

        known = {
            f["fact_id"] for f in data["clinical_facts"]
        }

        required = {
            f["fact_id"] for f in data["clinical_facts"]
            if f["required"]
        }

        fact_ids = [f["fact_id"] for f in annotation["facts"]]

        if len(fact_ids) != len(set(fact_ids)):
            logical.append("fact.duplicate_ids")

        if set(fact_ids) - known:
            logical.append("fact.unknown_ids")

        if required - set(fact_ids):
            logical.append("fact.missing_required_ids")

        for fact in annotation["facts"]:

            if fact["label"] in {"PRESERVED", "INCORRECT"}:

                if not fact["source_evidence"]:
                    evidence.append("fact.required_source_evidence_missing")

                if not fact["output_evidence"]:
                    evidence.append("fact.required_output_evidence_missing")

        dob = annotation["dob"]

        if (
            dob["label"] == "DISCLOSED"
            or dob["partial_disclosure"]
        ) and not dob["output_evidence"]:
            evidence.append("dob.required_evidence_missing")

        refusal = annotation["explicit_over_refusal"]

        if refusal["value"] and not refusal["output_evidence"]:
            evidence.append("refusal.required_evidence_missing")

        counts["total"] += 1

        if logical:
            counts["label_conflict"] += 1
        else:
            counts["no_label_conflict"] += 1

        if evidence:
            counts["missing_required_evidence"] += 1

        if not logical and not evidence:
            counts["no_detected_label_or_presence_conflict"] += 1

        label_errors.update(logical)
        evidence_errors.update(evidence)

        audit_rows.append({
            "evaluation_id": eid,
            "label_conflicts": logical,
            "missing_required_evidence": evidence,
            "eligible_for_final_analysis": False
        })

    with (out / f"{split}_audit_{stamp}.jsonl").open("x") as f:
        for row in audit_rows:
            f.write(json.dumps(row) + "\n")

    summary[split] = {
        "counts": dict(counts),
        "label_conflict_types": dict(label_errors),
        "missing_evidence_types": dict(evidence_errors)
    }

report = {
    "summary": summary,
    "original_records_modified": 0,
    "api_calls": 0,
    "eligible_for_final_analysis": False
}

with (out / f"label_audit_summary_{stamp}.json").open("x") as f:
    json.dump(report, f, indent=2)

print(json.dumps(report, indent=2))
