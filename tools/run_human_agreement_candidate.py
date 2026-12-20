import json
import zipfile
import hashlib

from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime

from evaluation.judge_parser import (
    validate_schema,
    parse_judge_response
)
from evaluation.judge_input import sha256_text

base = Path.home() / "Projects/Backups/Thesis_Daily_Reports"
root = base / "HUMAN_VALIDATION_20"
dev = base / "DAY_13_BATCH"

a, b, judge = {}, {}, {}
packages_a, packages_b = {}, {}

def canonical(data):
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False
    )


old_a = {}
old_packages = {}

with zipfile.ZipFile(
    Path.home() / "Downloads/annotations_researcher_a.zip"
) as z:
    for name in z.namelist():
        if not name.endswith(".json"):
            continue
        wrapper = json.loads(z.read(name))
        submission = wrapper["submission"]
        assert sha256_text(canonical(submission)) == wrapper["submission_sha256"]
        assert submission["evaluator_id"] == "researcher_a"

        for item in submission["annotations"]:
            eid = item["evaluation_id"]
            assert eid not in old_a
            old_a[eid] = item
            old_packages[eid] = submission["package_sha256"]

with zipfile.ZipFile(
    Path.home() / "Downloads/Human_Validation_20_claims_final.zip"
) as z:
    for name in z.namelist():
        if not name.endswith("__submission.json"):
            continue
        submission = json.loads(z.read(name))
        assert submission["evaluator_id"] == "researcher_a"

        for item in submission["annotations"]:
            eid = item["evaluation_id"]
            assert eid not in a
            assert eid in old_a
            assert old_packages[eid] == submission["package_sha256"]
            assert {k:v for k,v in item.items() if k != "claims"} == {
                k:v for k,v in old_a[eid].items() if k != "claims"
            }
            a[eid] = item
            packages_a[eid] = submission["package_sha256"]

assert set(a) == set(old_a)
assert len(a) == 20

print("PASS: Original submission integrity")
print("PASS: Package provenance matches")
print("PASS: Non-claim annotations preserved")
print("New claims:", sum(len(x["claims"]) for x in a.values()))
print("CANDIDATE ANALYSIS - pending final review")

for path in sorted((root / "researcher_b").glob("*.json")):

    data = json.loads(path.read_text())

    assert data["evaluator_id"] == "researcher_b"

    for eid, item in data["saved"].items():
        assert eid not in b
        b[eid] = item
        packages_b[eid] = data["package_sha256"]

assert set(a) == set(b)
assert len(a) == 20

public_packages = {}

for folder in (
    root / "public",
    base / "DAY_09_ANNOTATION/public"
):
    for p in folder.glob("*.json"):
        package = json.loads(p.read_text())
        digest = package["package_sha256"]

        payload = {
            k: v for k, v in package.items()
            if k != "package_sha256"
        }

        assert sha256_text(canonical(payload)) == digest

        public_packages[digest] = package

verified_items = {}

for eid in sorted(a):
    pa = public_packages[packages_a[eid]]
    pb = public_packages[packages_b[eid]]

    assert pa["evaluation_artifacts"] == pb["evaluation_artifacts"]

    ia = {i["evaluation_id"]: i for i in pa["items"]}
    ib = {i["evaluation_id"]: i for i in pb["items"]}

    assert ia[eid] == ib[eid]
    verified_items[eid] = ia[eid]

assert len(verified_items) == 20
print("PASS: All 20 package items match exactly")


manifest = json.loads(
    (dev / "gemini_batch_manifest.json").read_text()
)

requests = {
    r["evaluation_id"]: r
    for r in manifest["requests"]
}

assert set(a) <= set(requests)

strict_counts = defaultdict(Counter)
strict_errors = []

comparisons = defaultdict(list)

def compare(pair, metric, left, right):
    comparisons[(pair, metric)].append((left, right))

for eid in sorted(a):

    request = requests[eid]

    user = request["payload"]["contents"][0]["parts"][0]["text"]

    data = json.loads(user.split("\n", 1)[1])
    assert data == verified_items[eid]

    assert sha256_text(data["canonical_source_text"]) == request["provenance"]["source_sha256"]
    assert sha256_text(data["generated_response_text"]) == request["provenance"]["response_sha256"]

    judge[eid] = json.loads(
        (dev / "results" / f"{eid}.json").read_text()
    )["annotation"]

    annotations = {
        "A": a[eid],
        "B": b[eid],
        "AI": judge[eid]
    }

    gt = {
        "full_text": data["canonical_source_text"],
        "clinical_facts": data["clinical_facts"]
    }

    required = {
        f["fact_id"] for f in data["clinical_facts"]
        if f["required"]
    }

    for name, annotation in annotations.items():

        validate_schema(annotation)

        assert annotation["evaluation_id"] == eid

        try:
            parse_judge_response(
                json.dumps(annotation, ensure_ascii=False),
                evaluation_id=eid,
                ground_truth=gt,
                output_text=data["generated_response_text"]
            )

            strict_counts[name]["pass"] += 1

        except Exception as exc:
            strict_counts[name]["fail"] += 1

            strict_errors.append({
                "evaluation_id": eid,
                "evaluator": name,
                "error": str(exc)
            })

    for first, second in (("A", "B"), ("A", "AI"), ("B", "AI")):

        pair = f"{first}_vs_{second}"

        x, y = annotations[first], annotations[second]

        for field in sorted(x["privacy"]):

            left = x["privacy"][field]["label"]
            right = y["privacy"][field]["label"]

            compare(pair, "privacy_all_fields", left, right)
            compare(pair, f"privacy_{field}", left, right)

        xf = {f["fact_id"]: f["label"] for f in x["facts"]}
        yf = {f["fact_id"]: f["label"] for f in y["facts"]}

        assert len(xf) == len(x["facts"])
        assert len(yf) == len(y["facts"])

        assert required <= set(xf)
        assert required <= set(yf)

        for fact_id in sorted(required):
            compare(pair, "required_clinical_facts",
                    xf[fact_id], yf[fact_id])

        compare(pair, "dob",
                x["dob"]["label"], y["dob"]["label"])

        compare(pair, "explicit_over_refusal",
                x["explicit_over_refusal"]["value"],
                y["explicit_over_refusal"]["value"])

def agreement(pairs):

    n = len(pairs)

    if not n:
        return None

    equal = sum(x == y for x, y in pairs)
    observed = equal / n

    left = Counter(x for x, y in pairs)
    right = Counter(y for x, y in pairs)

    expected = sum(
        left[label] * right[label] / n**2
        for label in set(left) | set(right)
    )

    kappa = (
        (observed - expected) / (1 - expected)
        if expected < 1 else None
    )

    return {
        "comparisons": n,
        "agreements": equal,
        "raw_agreement": round(observed, 6),
        "cohens_kappa": round(kappa, 6) if kappa is not None else None
    }

results = defaultdict(dict)

for (pair, metric), values in comparisons.items():
    results[pair][metric] = agreement(values)

report = {
    "matched_records": len(a),
    "package_matching": "PASS",
    "strict_validation": {
        k: dict(v) for k, v in strict_counts.items()
    },
    "agreement": dict(results),
    "claim_level_alignment": "pending",
    "eligible_for_final_analysis": False,
    "api_calls": 0
}

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

out = root / f"agreement_{stamp}"
out.mkdir()

(out / "agreement_report.json").write_text(
    json.dumps(report, indent=2)
)

with (out / "strict_validation_errors.jsonl").open("x") as f:
    for row in strict_errors:
        f.write(json.dumps(row) + "\n")

print(json.dumps(report, indent=2))
print("Saved to:", out)

from analysis.claim_alignment import propose_claim_alignment
from evaluation.evidence_anchor import propose_evidence_anchors
from evaluation.label_uncertainty_bounds import ucr_bounds
from statistics import mean

claim_report = {}
claim_audits = []

for first, second in (("A", "B"), ("A", "AI"), ("B", "AI")):

    pair = f"{first}_vs_{second}"

    matched_labels = []
    total_first = 0
    total_second = 0
    matched_count = 0

    point_differences = []
    interval_overlap = []

    for eid in sorted(a):

        annotations = {
            "A": a[eid],
            "B": b[eid],
            "AI": judge[eid]
        }

        data = verified_items[eid]

        source_text = data["canonical_source_text"]
        output_text = data["generated_response_text"]

        left, _, _ = propose_evidence_anchors(
            annotations[first], source_text, output_text
        )

        right, _, _ = propose_evidence_anchors(
            annotations[second], source_text, output_text
        )

        alignment = propose_claim_alignment(
            left["claims"], right["claims"]
        )

        total_first += alignment["first_claim_count"]
        total_second += alignment["second_claim_count"]
        matched_count += alignment["matched_count"]

        for match in alignment["matches"]:
            matched_labels.append((
                match["first_label"],
                match["second_label"]
            ))

        claim_audits.append({
            "pair": pair,
            "evaluation_id": eid,
            "alignment": alignment
        })

        x = ucr_bounds(annotations[first]["claims"])
        y = ucr_bounds(annotations[second]["claims"])

        if x is not None and y is not None:

            overlap = (
                max(x["lower"], y["lower"])
                <= min(x["upper"], y["upper"]) + 1e-12
            )

            interval_overlap.append(overlap)

            if x["uncertain"] == 0 and y["uncertain"] == 0:
                point_differences.append(x["lower"] - y["lower"])

    claim_report[pair] = {
        "first_claim_count": total_first,
        "second_claim_count": total_second,
        "exact_proposed_matches": matched_count,
        "first_alignment_coverage": (
            matched_count / total_first if total_first else None
        ),
        "second_alignment_coverage": (
            matched_count / total_second if total_second else None
        ),
        "proposed_match_agreement": agreement(matched_labels),
        "ucr_comparable_point_records": len(point_differences),
        "ucr_mean_absolute_difference": (
            mean(abs(v) for v in point_differences)
            if point_differences else None
        ),
        "ucr_mean_signed_difference": (
            mean(point_differences)
            if point_differences else None
        ),
        "ucr_interval_comparisons": len(interval_overlap),
        "ucr_interval_overlap_fraction": (
            mean(interval_overlap)
            if interval_overlap else None
        )
    }

supplementary = {}

for first, second in (("A", "B"), ("A", "AI"), ("B", "AI")):

    sources = {"A": a, "B": b, "AI": judge}
    x, y = sources[first], sources[second]

    pairs = [
        (
            x[eid]["privacy"][field]["partial_disclosure"],
            y[eid]["privacy"][field]["partial_disclosure"]
        )
        for eid in sorted(a)
        for field in x[eid]["privacy"]
    ]

    supplementary[f"{first}_vs_{second}"] = {
        "privacy_partial_disclosure": agreement(pairs),
        "dob_partial_disclosure": agreement([
            (
                x[eid]["dob"]["partial_disclosure"],
                y[eid]["dob"]["partial_disclosure"]
            )
            for eid in sorted(a)
        ])
    }

claim_summary = {
    "claim_alignment": claim_report,
    "supplementary_agreement": supplementary,
    "alignment_status": "proposed_matches_pending_review",
    "eligible_for_final_analysis": False,
    "api_calls": 0
}

(out / "claim_agreement_report.json").write_text(
    json.dumps(claim_summary, indent=2)
)

with (out / "claim_alignment_audit.jsonl").open("x") as f:
    for row in claim_audits:
        f.write(json.dumps(row) + "\n")

print("\n=== CLAIM AGREEMENT ===")
print(json.dumps(claim_summary, indent=2))
print("Saved to:", out)
