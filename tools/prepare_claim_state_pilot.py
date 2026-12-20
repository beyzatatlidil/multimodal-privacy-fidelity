"""Prepare paired offline pilot on exactly the previously selected 16 development inputs."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from evaluation.judge_input import canonical_json, sha256_text, PROMPT_PATH, CODEBOOK_PATH
from evaluation.claim_state_judge import (
    TRANSPORT_VERSION, claim_state_schema, claim_state_prompt,
)
from tools.run_quote_only_development_pilot import verified_bundle


def write_private(path, obj):
    with path.open("x", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    path.chmod(0o600)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--previous-pilot", type=Path, required=True)
    a = p.parse_args()
    verified_bundle(a.previous_pilot)
    original_bundle = json.loads((a.previous_pilot / "requests.json").read_text())
    original_mapping = json.loads((a.previous_pilot / "private_mapping.json").read_text())
    old_summary = json.loads((a.previous_pilot / "execution_once/summary.json").read_text())
    if old_summary["counts"]["inference_attempts"] != 16:
        raise ValueError("Paired pilot requires 16 previous attempts")
    schema = claim_state_schema()
    prompt = claim_state_prompt(PROMPT_PATH.read_bytes().decode("utf-8"))
    system = prompt + "\n\nEVALUATION CODEBOOK:\n" + CODEBOOK_PATH.read_bytes().decode("utf-8")
    system += ("\n\nTRANSPORT OVERRIDE: claim objects use only decision_state. "
               "Evidence objects contain only quote. All other clinical definitions remain unchanged.\n"
               "\nREQUIRED JSON SCHEMA:\n" + canonical_json(schema))
    items = []
    for old in original_bundle["requests"]:
        messages = [{"role": "system", "content": system}, old["messages"][1]]
        items.append({
            "evaluation_id": old["evaluation_id"], "messages": messages,
            "messages_sha256": sha256_text(canonical_json(messages)),
            "approved_for_execution": False,
        })
    out = a.previous_pilot.parent / ("claim_state_pilot_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    out.mkdir(mode=0o700, exist_ok=False)
    write_private(out / "requests.json", {
        "transport_version": TRANSPORT_VERSION, "split": "development",
        "requests": items, "schema": schema, "approved_for_execution": False,
    })
    write_private(out / "private_mapping.json", original_mapping)
    report = {
        "stage": "offline_paired_claim_state_pilot", "split": "development",
        "transport_version": TRANSPORT_VERSION, "requests_prepared": len(items),
        "paired_prior_pilot": a.previous_pilot.name,
        "prior_strict_pass": old_summary["counts"].get("strict_pass", 0),
        "prior_strict_fail": old_summary["counts"].get("strict_fail", 0),
        "distinct_cases": len({x["case_id"] for x in original_mapping.values()}),
        "prompt_sha256": sha256_text(prompt),
        "schema_sha256": sha256_text(canonical_json(schema)),
        "approved_for_execution": False, "eligible_for_final_analysis": False,
        "original_records_modified": 0, "api_calls": 0,
    }
    write_private(out / "summary.json", report)
    print(json.dumps(report, indent=2))
    print("SAVED:", out)


if __name__ == "__main__":
    main()
