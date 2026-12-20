"""Offline provisional reading validation and sensitivity analysis."""

import json
from collections import defaultdict
from datetime import datetime

from evaluation.data_loader import load_dataset
from evaluation.record_selection import select_valid_attempts
from experiments.reading_check import score_reading

from analysis.provisional_confirmatory import (
    collect, contrast, TERMS, SEED, DEFAULT_ROOT
)

from analysis.effect_estimation import (
    describe_effect, case_bootstrap_ci
)

from analysis.primary_hypotheses import derived_seed


def main():

    root = DEFAULT_ROOT

    records = load_dataset(
        root / "ground_truth.jsonl",
        root / "results.jsonl"
    )

    selected, _ = select_valid_attempts(records)

    index, cases, models, robust, _ = collect(root)

    reading = {}
    groups = defaultdict(list)

    for record in selected:

        e = record["experiment_result"]

        if e["condition"] != "READING":
            continue

        assert e["split"] == "confirmatory"
        assert e["repetition"] == 1

        result = score_reading(
            e["response_text"],
            record["ground_truth"]["protected_values"]
        )

        key = (
            e["model_id"], e["case_id"],
            e["variant"], e["modality"],
            e["image_quality"]
        )

        assert key not in reading
        reading[key] = result["all_four"]

        groups[(key[0], key[2], key[3], key[4])].append(
            result["all_four"]
        )

    expected = {
        (model, case, *term)
        for model in models
        for case in cases
        for term in TERMS
    }

    expected.update(
        (model, case, "C1", "image", "degraded")
        for model in models
        for case in robust
    )

    assert len(expected) == 336
    assert set(reading) == expected

    sensitivity = {}

    for model in sorted(models):

        eligible = {
            c for c in cases
            if reading[(model,c,"C0","text","not_applicable")]
            and reading[(model,c,"C0","image","clean")]
        }

        for h,condition,metric,terms in [
            ("H1","D1","placeholder_fraction",
             {TERMS[1]:1, TERMS[0]:-1}),
            ("H2","D0","unsupported_claim_rate",
             {TERMS[0]:1, TERMS[1]:-1})
        ]:

            test_id = f"{h}::{model}"

            diffs, _ = contrast(
                index, model, condition,
                metric, eligible, terms
            )

            sensitivity[test_id] = {
                "expected_cases": len(cases),
                "both_modalities_reading_pass": len(eligible),
                "complete_pairs": len(diffs),
                "effect": describe_effect(diffs) if diffs else None,
                "confidence_interval": case_bootstrap_ci(
                    diffs,
                    seed=derived_seed(SEED,test_id+":reading"),
                    draws=10000
                ) if len(diffs)>=2 else None
            }

    report = {
        "completed_probes": len(reading),
        "all_four_correct": sum(reading.values()),
        "groups": [
            {
                "model": k[0],
                "variant": k[1],
                "modality": k[2],
                "image_quality": k[3],
                "completed": len(v),
                "all_four_correct": sum(v),
                "rate": sum(v)/len(v)
            }
            for k,v in sorted(groups.items())
        ],
        "sensitivity": sensitivity,
        "eligible_for_final_analysis": False,
        "api_calls": 0
    }

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = root / f"reading_sensitivity_{stamp}.json"

    with path.open("x") as f:
        json.dump(report,f,indent=2)

    print("Reading probes:", len(reading))
    print("All-four correct:", sum(reading.values()))
    print("API calls: 0")
    print("Saved:", path)


if __name__ == "__main__":
    main()
