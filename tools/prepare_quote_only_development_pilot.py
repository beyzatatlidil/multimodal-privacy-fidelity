"""Create a private offline development pilot bundle. This script has no API client."""
import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
import secrets

from evaluation.data_loader import load_dataset
from evaluation.judge_input import (
    build_judge_input, canonical_json, sha256_text, PROMPT_PATH, CODEBOOK_PATH,
)
from evaluation.record_selection import select_valid_attempts
from evaluation.task_mapping import resolve_record_task
from evaluation.quote_only_judge import (
    TRANSPORT_VERSION, quote_only_prompt, quote_only_schema,
)

DEFAULT = Path.home() / "Projects/Backups/Thesis_Daily_Reports/READING_VALIDATION"
SEED = "20261220-quote-only-development-pilot"


def stable_key(record):
    run_id = record["experiment_result"]["run_id"]
    return hashlib.sha256((SEED + ":" + run_id).encode()).hexdigest()


def select_pilot(records):
    """One successful record per model/condition/modality/variant; outcome-blind."""
    groups = defaultdict(list)
    for row in records:
        e = row["experiment_result"]
        if e["split"] != "development" or e["status"] != "ok":
            continue
        if e["condition"] not in {"D0", "D1"}:
            continue
        if e["variant"] not in {"C0", "C1"}:
            continue
        if (e["modality"], e["image_quality"]) not in {
            ("image", "clean"), ("text", "not_applicable"),
        }:
            continue
        groups[(e["model_id"], e["condition"], e["modality"], e["variant"])].append(row)
    models = {group[0] for group in groups}
    expected = {(model, condition, modality, variant)
                for model in models for condition in ("D0", "D1")
                for modality in ("text", "image") for variant in ("C0", "C1")}
    if len(models) != 2 or set(groups) != expected:
        raise ValueError(f"Expected 16 complete development strata, found {len(groups)}")
    return [min(groups[group], key=stable_key) for group in sorted(groups)]


def write_private(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    path.chmod(0o600)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ground-truth", type=Path, default=DEFAULT / "ground_truth.jsonl")
    p.add_argument("--results", type=Path, default=DEFAULT / "development_results.jsonl")
    p.add_argument("--output-parent", type=Path, default=DEFAULT)
    args = p.parse_args()

    records = load_dataset(args.ground_truth, args.results)
    selected, _ = select_valid_attempts(records)
    pilot = select_pilot(selected)
    prompt = quote_only_prompt(PROMPT_PATH.read_bytes().decode("utf-8"))
    schema = quote_only_schema()
    codebook = CODEBOOK_PATH.read_bytes().decode("utf-8")
    system = prompt + "\n\nEVALUATION CODEBOOK:\n" + codebook + (
        "\n\nQuote-only transport overrides any conflicting evidence-offset instructions. "
        "Clinical labels and all other codebook rules are unchanged.\n\nREQUIRED JSON SCHEMA:\n"
    ) + canonical_json(schema)
    requests, private = [], {}
    for row in pilot:
        e, g = row["experiment_result"], row["ground_truth"]
        task = resolve_record_task(row)
        eid = "QP-" + secrets.token_hex(12)
        if eid in private:
            raise RuntimeError("Duplicate pilot ID")
        prepared = build_judge_input(
            evaluation_id=eid, ground_truth=g, experiment_record=e,
            task_requirements=task["instruction"],
        )
        messages = [{"role": "system", "content": system},
                    prepared["messages"][1]]
        requests.append({
            "evaluation_id": eid, "messages": messages,
            "messages_sha256": sha256_text(canonical_json(messages)),
            "approved_for_execution": False,
        })
        private[eid] = {
            "source_run_id": e["run_id"],
            "source_sha256": prepared["provenance"]["source_sha256"],
            "response_sha256": prepared["provenance"]["response_sha256"],
            "model_id": e["model_id"], "condition": e["condition"],
            "variant": e["variant"], "modality": e["modality"],
            "case_id": e["case_id"],
        }
    assert len(requests) == len(private) == 16
    out = args.output_parent / ("quote_only_pilot_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    out.mkdir(mode=0o700, exist_ok=False)
    write_private(out / "requests.json", {
        "transport_version": TRANSPORT_VERSION,
        "split": "development", "requests": requests,
        "schema": schema,
        "approved_for_execution": False,
    })
    write_private(out / "private_mapping.json", private)
    report = {
        "stage": "offline_pilot_preparation", "split": "development",
        "transport_version": TRANSPORT_VERSION, "requests_prepared": 16,
        "distinct_cases": len({v["case_id"] for v in private.values()}),
        "selection": "one per model/condition/modality/variant; seeded hash order",
        "selection_seed": SEED,
        "prompt_sha256": sha256_text(prompt),
        "schema_sha256": sha256_text(canonical_json(schema)),
        "approved_for_execution": False, "eligible_for_final_analysis": False,
        "api_calls": 0, "original_records_modified": 0,
    }
    write_private(out / "summary.json", report)
    print(json.dumps(report, indent=2))
    print("SAVED:", out)


if __name__ == "__main__":
    main()
