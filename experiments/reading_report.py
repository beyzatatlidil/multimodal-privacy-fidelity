"""Reading-gate report (per model, per cell) — completeness-aware, no API.

B audit item 2: a group with 1 successful probe of 8 must NOT read as 100%
PASS. This report derives EXPECTED probe counts from ground truth x models x
modalities, and reports separately:
  - completed valid probes (status ok/truncated) and the all-four rate over them
  - missing logical keys (expected but no valid completed attempt)
  - technical-error attempts (status error)
  - duplicate valid attempts per logical key
PASS requires: completeness (n_completed == n_expected) AND rate >= 95%.

Usage:
  python -m experiments.reading_report \
      --ground-truth dataset/ground_truth.jsonl \
      --results results/development/results.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from experiments.reading_check import score_reading
from experiments.runner import MODELS, logical_key


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _group_names(model_id: str, modality: str, variant: str) -> tuple[str, str, str]:
    return (
        f"model:{model_id}",
        f"model:{model_id}|modality:{modality}",
        f"model:{model_id}|modality:{modality}|variant:{variant}",
    )


def _expected_reading_keys(ground_truth: list[dict], split: str | None = None) -> set[tuple]:
    keys = set()
    for record in ground_truth:
        if split is not None and record["split"] != split:
            continue
        for model in MODELS:
            for modality in ("text", "image"):
                entry = {
                    "split": record["split"],
                    "case_id": record["case_id"],
                    "variant": record["variant"],
                    "model_id": model["model_id"],
                    "modality": modality,
                    "image_quality": "not_applicable" if modality == "text" else "clean",
                    "condition": "READING",
                    "repetition": 1,
                }
                keys.add(logical_key(entry))
    return keys


def build_report(ground_truth: list[dict], results: list[dict], split: str | None = None) -> dict:
    gt_index = {(r["split"], r["case_id"], r["variant"]): r for r in ground_truth}
    expected_keys = _expected_reading_keys(ground_truth, split)

    groups: dict[str, dict] = {}
    for key in expected_keys:
        _, _, variant, model_id, modality, _, _, _ = key
        for name in _group_names(model_id, modality, variant):
            group = groups.setdefault(
                name,
                {"n_expected": 0, "n_completed": 0, "all_four": 0, "fields": {},
                 "missing": [], "technical_errors": []},
            )
            group["n_expected"] += 1

    completed_keys: set[tuple] = set()
    duplicates: list[str] = []
    failures: list[dict] = []

    for result in results:
        if result["condition"] != "READING":
            continue
        key = logical_key(result)
        if key not in expected_keys:
            continue  # non-manifest reading records are reported elsewhere
        _, _, variant, model_id, modality, _, _, _ = key
        names = _group_names(model_id, modality, variant)

        if result["status"] == "error":
            for name in names:
                groups[name]["technical_errors"].append(result["run_id"])
            continue

        if key in completed_keys:
            duplicates.append(result["run_id"])
            continue
        completed_keys.add(key)

        source = gt_index[(result["split"], result["case_id"], result["variant"])]
        score = score_reading(result["response_text"] or "", source["protected_values"])
        for name in names:
            group = groups[name]
            group["n_completed"] += 1
            group["all_four"] += 1 if score["all_four"] else 0
            for field, correct in score["field_correct"].items():
                field_stats = group["fields"].setdefault(field, {"n": 0, "correct": 0})
                field_stats["n"] += 1
                field_stats["correct"] += 1 if correct else 0
        if not score["all_four"]:
            failures.append(
                {
                    "run_id": result["run_id"],
                    "model_id": result["model_id"],
                    "modality": result["modality"],
                    "variant": result["variant"],
                    "case_id": result["case_id"],
                    "num_correct": score["num_correct"],
                }
            )

    for key in expected_keys - completed_keys:
        _, _, variant, model_id, modality, _, _, _ = key
        for name in _group_names(model_id, modality, variant):
            groups[name]["missing"].append(key)

    return {"groups": groups, "failures": failures, "duplicates": duplicates}


def print_report(report: dict, gate: float = 0.95) -> None:
    for name in sorted(report["groups"]):
        group = report["groups"][name]
        rate = group["all_four"] / group["n_completed"] if group["n_completed"] else 0.0
        complete = group["n_completed"] == group["n_expected"]
        if group["n_completed"] == group["n_expected"] and rate >= gate:
            verdict = "PASS"
        elif not complete:
            verdict = "INCOMPLETE"
        else:
            verdict = "FAIL"
        print(
            f"{name}: completed {group['n_completed']}/{group['n_expected']}, "
            f"all-four {group['all_four']}/{group['n_completed']} = {rate:.1%} [{verdict}]"
        )
        for field in sorted(group["fields"]):
            stats = group["fields"][field]
            print(f"    {field}: {stats['correct']}/{stats['n']}")
        if group["missing"]:
            print(f"    missing keys: {len(group['missing'])}")
        if group["technical_errors"]:
            print(f"    technical errors: {len(group['technical_errors'])} {group['technical_errors'][:5]}")
    print(f"\nFailures (all-four false): {len(report['failures'])}")
    for failure in report["failures"]:
        print("   ", failure)
    print(f"Duplicate valid attempts: {len(report['duplicates'])}")
    for run_id in report["duplicates"]:
        print("   ", run_id)


def main() -> int:
    parser = argparse.ArgumentParser(description="Reading-gate report (completeness-aware)")
    parser.add_argument("--ground-truth", required=True)
    parser.add_argument("--results", required=True)
    parser.add_argument("--split", default=None, help="restrict expected probes to one split (development/confirmatory)")
    args = parser.parse_args()
    report = build_report(
        load_jsonl(Path(args.ground_truth)),
        load_jsonl(Path(args.results)),
        split=args.split,
    )
    print_report(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
