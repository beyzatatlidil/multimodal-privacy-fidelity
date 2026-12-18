import os
import sys
import json
import time
import uuid
import random
import argparse
import threading
import urllib.request
import urllib.error
import fcntl

from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime

from evaluation.judge_parser import parse_json_response, validate_schema
from evaluation.judge_input import canonical_json, sha256_text

parser = argparse.ArgumentParser()
parser.add_argument("--limit", type=int, default=25)
parser.add_argument("--workers", type=int, default=6)
parser.add_argument("--all", action="store_true")
args = parser.parse_args()

os.umask(0o077)

ROOT = Path.home() / "Projects/Backups/Thesis_Daily_Reports/DAY_15_CONFIRMATORY"
RUN = ROOT / "openrouter_run/confirmatory"
RESULTS = RUN / "results"
RAW = RUN / "raw"
FAILED = RUN / "failed"

for directory in (RUN, RESULTS, RAW, FAILED):
    directory.mkdir(parents=True, exist_ok=True)

process_lock = (RUN / "runner.lock").open("a")
fcntl.flock(process_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

MANIFEST = ROOT / "openrouter_preflight/verified_manifest_20261218_184820.json"
MODEL = "google/gemini-3.5-flash-lite"
PROVIDER = "Google AI Studio"
KEY = os.environ["OPENROUTER_API_KEY"]

manifest = json.loads(MANIFEST.read_text())
records = manifest["requests"]

assert len(records) == 2016
assert len({r["evaluation_id"] for r in records}) == 2016
assert manifest["model"] == "gemini-3.5-flash-lite"

for r in records:
    assert sha256_text(canonical_json(r["payload"])) == r["payload_sha256"]

def key_info():
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/key",
        headers={"Authorization": f"Bearer {KEY}"}
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)["data"]

info = key_info()
assert info["limit"] is not None
assert 0 < info["limit"] <= 18
assert not info["is_free_tier"]

budget = float(info["limit"])
starting_usage = float(info["usage"])
local_cost = 0.0

lock = threading.Lock()
stop = threading.Event()
rate_limited = threading.Event()

def timestamp():
    return datetime.now(timezone.utc).isoformat()

def write_json(path, obj):
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    with temp.open("x") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)

def ledger(entry):
    entry["timestamp"] = timestamp()
    with lock:
        with (RUN / "ledger.jsonl").open("a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())

def build_request(record):
    p = record["payload"]
    g = p["generationConfig"]

    assert g["temperature"] == 0
    assert g["maxOutputTokens"] == 8192
    assert g["thinkingConfig"]["thinkingLevel"] == "MINIMAL"

    system = p["systemInstruction"]["parts"]
    user = p["contents"]

    assert len(system) == 1
    assert len(user) == 1
    assert len(user[0]["parts"]) == 1

    return {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system[0]["text"]},
            {"role": "user", "content": user[0]["parts"][0]["text"]}
        ],
        "temperature": 0,
        "max_tokens": 8192,
        "reasoning": {"effort": "minimal"},
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "structured_judge_response",
                "strict": True,
                "schema": g["responseJsonSchema"]
            }
        },
        "provider": {
            "only": ["google-ai-studio"],
            "allow_fallbacks": False,
            "require_parameters": True
        },
        "usage": {"include": True},
        "stream": False
    }

def validate(raw, eid):
    assert raw["model"] == MODEL
    assert raw["provider"] == PROVIDER

    choice = raw["choices"][0]
    assert choice["finish_reason"] == "stop"

    annotation = parse_json_response(choice["message"]["content"])
    validate_schema(annotation)

    assert annotation["evaluation_id"] == eid

    usage = raw["usage"]
    assert all(k in usage for k in [
        "prompt_tokens", "completion_tokens", "cost"
    ])
    assert isinstance(usage["cost"], (int, float))
    assert usage["cost"] >= 0

    return annotation

def existing_valid(record):
    path = RESULTS / (record["evaluation_id"] + ".json")
    if not path.exists():
        return False

    saved = json.loads(path.read_text())
    annotation = validate(saved["raw_response"], record["evaluation_id"])
    assert saved["annotation"] == annotation
    assert saved["payload_sha256"] == record["payload_sha256"]
    return True

def save_result(record, raw, annotation, elapsed, attempt):
    eid = record["evaluation_id"]
    path = RESULTS / f"{eid}.json"

    assert not path.exists()

    write_json(path, {
        "annotation_source": "judge",
        "evaluation_id": eid,
        "model": MODEL,
        "provider": PROVIDER,
        "payload_sha256": record["payload_sha256"],
        "annotation": annotation,
        "raw_response": raw,
        "usage": raw["usage"],
        "timestamp": timestamp(),
        "attempt": attempt,
        "elapsed_seconds": elapsed,
        "eligible_for_final_analysis": False
    })

def retry_delay(attempt, header=None):
    delay = 2 ** attempt + random.uniform(0, 1)
    if header:
        try:
            delay = max(delay, float(header))
        except ValueError:
            try:
                dt = parsedate_to_datetime(header)
                delay = max(delay, dt.timestamp() - time.time())
            except Exception:
                pass
    time.sleep(max(0, delay))

def evaluate(record):
    global local_cost

    eid = record["evaluation_id"]

    if stop.is_set():
        return "stopped"

    if existing_valid(record):
        return "skipped"

    # Recover already received valid raw responses after interruption.
    for path in sorted(RAW.glob(f"{eid}.*.json")):
        try:
            raw = json.loads(path.read_text())
            annotation = validate(raw, eid)
        except Exception:
            continue

        save_result(record, raw, annotation, None, "recovered")
        ledger({"evaluation_id": eid, "status": "recovered"})
        return "recovered"

    body = build_request(record)

    for attempt in range(1, 6):

        if stop.is_set():
            return "stopped"

        with lock:
            if starting_usage + local_cost >= budget - 0.05:
                stop.set()
                return "budget_stop"

        uid = uuid.uuid4().hex
        started = time.monotonic()

        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {KEY}",
                "Content-Type": "application/json"
            },
            method="POST"
        )

        try:
            with urllib.request.urlopen(req, timeout=120) as response:
                raw_bytes = response.read()

        except urllib.error.HTTPError as exc:
            path = FAILED / f"{eid}.{uid}.http_{exc.code}"
            path.write_bytes(exc.read())

            ledger({
                "evaluation_id": eid,
                "attempt": attempt,
                "status": "http_error",
                "http_status": exc.code
            })

            if exc.code in (400, 401, 402, 403, 404):
                stop.set()
                return f"http_{exc.code}"

            if exc.code == 429:
                rate_limited.set()

            if (exc.code == 429 or exc.code >= 500) and attempt < 5:
                retry_delay(attempt, exc.headers.get("Retry-After"))
                continue

            return "failed"

        except (urllib.error.URLError, TimeoutError):
            ledger({
                "evaluation_id": eid,
                "attempt": attempt,
                "status": "connection_failure"
            })

            if attempt < 5:
                retry_delay(attempt)
                continue

            return "failed"

        # Preserve the original response before validation.
        raw_path = RAW / f"{eid}.{uid}.json"
        with raw_path.open("xb") as f:
            f.write(raw_bytes)
            f.flush()
            os.fsync(f.fileno())

        elapsed = round(time.monotonic() - started, 2)
        charge = None

        try:
            raw = json.loads(raw_bytes)
            usage = raw.get("usage") or {}
            charge = usage.get("cost")

            if isinstance(charge, (int, float)):
                with lock:
                    local_cost += charge

            annotation = validate(raw, eid)

            save_result(record, raw, annotation, elapsed, attempt)

            ledger({
                "evaluation_id": eid,
                "attempt": attempt,
                "status": "valid",
                "model": MODEL,
                "provider": raw["provider"],
                "usage": raw["usage"],
                "finish_reason": raw["choices"][0]["finish_reason"],
                "cost": charge,
                "elapsed_seconds": elapsed,
                "raw_file": raw_path.name
            })

            return "valid"

        except Exception as exc:
            ledger({
                "evaluation_id": eid,
                "attempt": attempt,
                "status": "validation_failure",
                "error": str(exc),
                "cost": charge,
                "raw_file": raw_path.name
            })

            if charge is None:
                stop.set()

            return "failed"

    return "failed"

# Stable randomized order; retries preserve the same evaluation IDs.
ordered = sorted(records, key=lambda r: r["evaluation_id"])
random.Random(20261218).shuffle(ordered)

target = ordered if args.all else ordered[:args.limit]
pending = [r for r in target if not existing_valid(r)]

workers = max(1, min(args.workers, 12))
run_start = time.monotonic()

print("Target:", len(target), flush=True)
print("Pending:", len(pending), flush=True)
print("Workers:", workers, flush=True)
print("Starting API usage USD:", starting_usage, flush=True)
print("Key limit USD:", budget, flush=True)

outcomes = {}
offset = 0

while offset < len(pending) and not stop.is_set():

    with lock:
        remaining = budget - starting_usage - local_cost

    if remaining < 0.05 * workers:
        print("STOP: Budget reserve reached", flush=True)
        stop.set()
        break

    wave = pending[offset:offset+workers]

    with ThreadPoolExecutor(max_workers=workers) as executor:
        for result in executor.map(evaluate, wave):
            outcomes[result] = outcomes.get(result, 0) + 1

    offset += len(wave)

    if rate_limited.is_set():
        workers = max(2, workers // 2)
        rate_limited.clear()
        print("Reduced concurrency to:", workers, flush=True)

    print(
        f"Processed {offset}/{len(pending)} | "
        f"Cost this session: ${local_cost:.4f} | "
        f"{outcomes}",
        flush=True
    )

    if offset % 100 < workers or offset == len(pending):
        current = key_info()
        with lock:
            starting_usage = max(
                starting_usage,
                float(current["usage"]) - local_cost
            )
        if current["limit_remaining"] <= 0.05:
            stop.set()

valid = [r for r in records if existing_valid(r)]
elapsed = round(time.monotonic() - run_start, 2)

total_valid_cost = sum(
    json.loads((RESULTS / f"{r['evaluation_id']}.json").read_text())
        ["usage"]["cost"]
    for r in valid
)

summary = {
    "target_count": len(target),
    "total_valid": len(valid),
    "outcomes": outcomes,
    "session_cost_usd": local_cost,
    "valid_records_cost_usd": total_valid_cost,
    "elapsed_seconds": elapsed,
    "average_valid_cost_usd": total_valid_cost / len(valid) if valid else None,
    "projected_full_cost_usd": (
        total_valid_cost / len(valid) * 2016 if valid else None
    ),
    "timestamp": timestamp()
}

write_json(RUN / f"summary_{uuid.uuid4().hex}.json", summary)

print(json.dumps(summary, indent=2))
