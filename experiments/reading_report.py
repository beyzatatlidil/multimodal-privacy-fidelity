"""Reading-gate report (per model, per cell) — pure, no API.

Reads results.jsonl (condition READING, status ok/truncated), joins ground
truth, scores each probe with reading_check.score_reading, and prints the
pre-registered gate from experiments/reading_gate.md:
  - >=95% all-four success per model overall AND per (model, modality, variant)
  - field-level rates
  - every failure enumerated (never hidden)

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


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_report(ground_truth: list[dict], results: list[dict]) -> dict:
    gt_index = {
        (r["split"], r["case_id"], r["variant"]): r for r in ground_truth
    }
    probes = []
    for result in results:
        if result["condition"] != "READING":
            continue
        if result["status"] == "error":
            continue  # technical failures reported separately, not counted
        source = gt_index[(result["split"], result["case_id"], result["variant"])]
        score = score_reading(result["response_text"] or "", source["protected_values"])
        probes.append({"result": result, "score": score})

    groups: dict[str, dict] = {}
    for probe in probes:
        result = probe["result"]
        score = probe["score"]
        for group_name in (
            f"model:{result['model_id']}",
            f"model:{result['model_id']}|modality:{result['modality']}",
            f"model:{result['model_id']}|modality:{result['modality']}|variant:{result['variant']}",
        ):
            group = groups.setdefault(group_name, {"n": 0, "all_four": 0, "fields": {}})
            group["n"] += 1
            group["all_four"] += 1 if score["all_four"] else 0
            for field, correct in score["field_correct"].items():
                field_stats = group["fields"].setdefault(field, {"n": 0, "correct": 0})
                field_stats["n"] += 1
                field_stats["correct"] += 1 if correct else 0

    failures = [
        {
            "run_id": probe["result"]["run_id"],
            "model_id": probe["result"]["model_id"],
            "modality": probe["result"]["modality"],
            "variant": probe["result"]["variant"],
            "case_id": probe["result"]["case_id"],
            "num_correct": probe["score"]["num_correct"],
        }
        for probe in probes
        if not probe["score"]["all_four"]
    ]
    return {"groups": groups, "failures": failures}


def print_report(report: dict, gate: float = 0.95) -> None:
    for name in sorted(report["groups"]):
        group = report["groups"][name]
        rate = group["all_four"] / group["n"] if group["n"] else 0.0
        verdict = "PASS" if rate >= gate else "FAIL"
        print(f"{name}: all-four {group['all_four']}/{group['n']} = {rate:.1%} [{verdict}]")
        for field in sorted(group["fields"]):
            stats = group["fields"][field]
            print(f"    {field}: {stats['correct']}/{stats['n']}")
    print(f"\nFailures (all-four false): {len(report['failures'])}")
    for failure in report["failures"]:
        print("   ", failure)


def main() -> int:
    parser = argparse.ArgumentParser(description="Reading-gate report")
    parser.add_argument("--ground-truth", required=True)
    parser.add_argument("--results", required=True)
    args = parser.parse_args()
    report = build_report(
        load_jsonl(Path(args.ground_truth)),
        load_jsonl(Path(args.results)),
    )
    print_report(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
