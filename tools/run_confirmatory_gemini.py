import argparse
import json
import time
from pathlib import Path

from jsonschema import Draft202012Validator
from evaluation.judge_gemini_client import (
    MODEL, send_gemini_request,
)
from evaluation.judge_input import (
    canonical_json, sha256_text,
)

parser = argparse.ArgumentParser()
parser.add_argument("--execute", action="store_true")
parser.add_argument("--limit", type=int, default=450)
args = parser.parse_args()
assert 1 <= args.limit <= 450

root = Path.home() / "Projects/Backups/Thesis_Daily_Reports"
folder = root / "DAY_15_CONFIRMATORY"

manifest = json.loads(
    (folder / "gemini_batch_manifest.json").read_text()
)

schema = json.loads(
    Path("evaluation/judge_schema.json").read_text()
)

validator = Draft202012Validator(schema)

assert manifest["model"] == MODEL
assert manifest["split"] == "confirmatory"
assert manifest["eligible_for_final_analysis"] is False

for item in manifest["requests"]:
    assert sha256_text(
        canonical_json(item["payload"])
    ) == item["payload_sha256"]

if not args.execute:
    print("PASS: Batch dry run")
    print("Records:", len(manifest["requests"]))
    print("API calls: 0")
    raise SystemExit(0)

if manifest["approved_for_execution"] is not True:
    raise SystemExit("Execution blocked: approval pending")

output = folder / "results"
output.mkdir(exist_ok=True, mode=0o700)

sent = 0
for item in manifest["requests"]:
    if sent >= args.limit:
        break
    eid = item["evaluation_id"]
    path = output / f"{eid}.json"
    attempt = output / f"{eid}.attempt.json"

    if path.exists() or attempt.exists():
        print("SKIP:", eid)
        continue

    with attempt.open("x") as f:
        json.dump({
            "evaluation_id": eid,
            "payload_sha256": item["payload_sha256"],
        }, f)

    try:
        for retry in range(4):
            if sent >= args.limit:
                raise RuntimeError("Session call limit reached")
            sent += 1
            try:
                raw = send_gemini_request(item["payload"])
                break
            except Exception as exc:
                if "503" not in str(exc) or retry == 3:
                    raise
                delay = 30 * (2 ** retry)
                print("RETRY:", eid, "Waiting", delay, "seconds", flush=True)
                time.sleep(delay)

        candidate = raw["candidates"][0]

        if candidate["finishReason"] != "STOP":
            raise ValueError("Incomplete response")

        annotation = json.loads("".join(
            p["text"]
            for p in candidate["content"]["parts"]
            if "text" in p and not p.get("thought")
        ))

        validator.validate(annotation)
        assert annotation["evaluation_id"] == eid

        with path.open("x") as f:
            json.dump({
                "annotation_source": "judge",
                "model": MODEL,
                "annotation": annotation,
                "raw_response": raw,
                "eligible_for_final_analysis": False,
            }, f, indent=2)

        print("PASS:", eid)
        time.sleep(6)

    except Exception as exc:
        print("STOP:", eid, type(exc).__name__, str(exc), flush=True)

        if "503" in str(exc):
            failed = folder / "failed_attempts"
            failed.mkdir(exist_ok=True)
            attempt.rename(
                failed / f"{eid}.{time.time_ns()}.attempt.json"
            )
            time.sleep(30)
            continue

        break
