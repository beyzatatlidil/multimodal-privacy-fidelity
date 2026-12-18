import json
from pathlib import Path
from collections import defaultdict
from datetime import datetime

from experiments.reading_check import score_reading
from evaluation.judge_input import sha256_text

root = Path.home() / "Projects/Backups/Thesis_Daily_Reports/READING_VALIDATION"

def read_jsonl(path):
    return [
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ]

gt = {
    (r["case_id"], r["variant"]): r
    for r in read_jsonl(root / "ground_truth.jsonl")
    if r["split"] == "development"
}

results = read_jsonl(root / "development_results.jsonl")

models = (
    "mistralai/mistral-small-3.2-24b-instruct",
    "qwen/qwen3-vl-8b-instruct"
)

expected = {
    (case, variant, model, modality)
    for case, variant in gt
    for model in models
    for modality in ("text", "image")
}

assert len(expected) == 64

attempts = defaultdict(list)

for r in results:
    if r["split"] != "development":
        continue

    if r["condition"] != "READING":
        continue

    if r["image_quality"] == "degraded":
        continue

    key = (
        r["case_id"], r["variant"],
        r["model_id"], r["modality"]
    )

    assert r["repetition"] == 1
    assert key in expected

    attempts[key].append(r)

rows = []
missing = []
duplicates = []
technical_errors = []

for key in sorted(expected):

    valid = [
        r for r in attempts[key]
        if r["status"] in {"ok", "truncated"}
    ]

    technical_errors.extend(
        r["run_id"] for r in attempts[key]
        if r["status"] == "error"
    )

    if not valid:
        missing.append(key)
        continue

    if len(valid) > 1:
        duplicates.append(key)

    r = valid[0]
    source = gt[(r["case_id"], r["variant"])]

    assert sha256_text(source["full_text"]) == r["source_sha256"]

    score = score_reading(
        r["response_text"] or "",
        source["protected_values"]
    )

    rows.append({
        "split": "development",
        "case_id": r["case_id"],
        "variant": r["variant"],
        "model_id": r["model_id"],
        "modality": r["modality"],
        "image_quality": r["image_quality"],
        "condition": "READING",
        "repetition": r["repetition"],
        "run_id": r["run_id"],
        "status": r["status"],
        "all_four_correct": score["all_four"],
        "field_correct": score["field_correct"],
        "eligible_for_final_analysis": False
    })

groups = []

for model in models:
    for modality in ("text", "image"):
        for variant in ("C0", "C1"):

            cell = [
                r for r in rows
                if r["model_id"] == model
                and r["modality"] == modality
                and r["variant"] == variant
            ]

            success = sum(
                r["all_four_correct"] for r in cell
            )

            groups.append({
                "model": model,
                "modality": modality,
                "variant": variant,
                "expected": 8,
                "completed": len(cell),
                "success": success,
                "rate": success / len(cell) if cell else None,
                "gate_pass": len(cell) == 8 and success / 8 >= 0.95
            })

report = {
    "expected": len(expected),
    "completed": len(rows),
    "all_four_correct": sum(r["all_four_correct"] for r in rows),
    "missing": missing,
    "duplicate_keys": duplicates,
    "technical_error_attempts": technical_errors,
    "groups": groups,
    "scorer_source_commit": (
        root / "source_commit.txt"
    ).read_text().strip(),
    "eligible_for_final_analysis": False,
    "api_calls": 0
}

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

with (root / f"reading_rows_{stamp}.jsonl").open("x") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

with (root / f"reading_report_{stamp}.json").open("x") as f:
    json.dump(report, f, indent=2)

print(json.dumps(report, indent=2))
