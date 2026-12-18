import json
import os
import sys
import time
import uuid
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime, timezone

from evaluation.judge_parser import (
    parse_json_response,
    validate_schema,
)

BASE = Path.home() / "Projects/Backups/Thesis_Daily_Reports"
DEV = BASE / "DAY_13_BATCH"
OUT = BASE / "DAY_15_CONFIRMATORY/openrouter_run/smoke"
MODEL = "google/gemini-3.5-flash-lite"

OUT.mkdir(parents=True, exist_ok=True)
OUT.chmod(0o700)

manifest = json.loads(
    (DEV / "gemini_batch_manifest.json").read_text()
)

selected = {}

for r in manifest["requests"]:
    eid = r["evaluation_id"]
    if (DEV / "results" / f"{eid}.json").exists():
        selected.setdefault(r["document_type"], r)

assert len(selected) == 4, "Expected four document types"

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

for doc, record in selected.items():
    build_request(record)
    print("PASS: Request prepared:", doc)

if "--execute" not in sys.argv:
    print("PASS: DRY RUN, API calls: 0")
    sys.exit(0)

key = os.environ["OPENROUTER_API_KEY"]

check = urllib.request.Request(
    "https://openrouter.ai/api/v1/key",
    headers={"Authorization": f"Bearer {key}"}
)

with urllib.request.urlopen(check, timeout=30) as res:
    info = json.load(res)["data"]

assert info.get("limit_remaining") is not None, "Set key limit first"
assert 16.5 <= info["limit_remaining"] <= 18.0
assert not info["is_free_tier"]

for doc, record in selected.items():
    eid = record["evaluation_id"]
    destination = OUT / f"{eid}.json"

    if destination.exists():
        print("SKIP:", eid)
        continue

    body = build_request(record)
    stamp = uuid.uuid4().hex

    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    started = time.monotonic()

    try:
        with urllib.request.urlopen(req, timeout=120) as res:
            raw_bytes = res.read()
    except urllib.error.HTTPError as exc:
        (OUT / f"{eid}.{stamp}.error").write_bytes(exc.read())
        print("STOP: HTTP", exc.code)
        raise

    (OUT / f"{eid}.{stamp}.raw.json").write_bytes(raw_bytes)

    raw = json.loads(raw_bytes)
    choice = raw["choices"][0]
    annotation = parse_json_response(choice["message"]["content"])

    validate_schema(annotation)

    assert annotation["evaluation_id"] == eid
    assert choice["finish_reason"] == "stop"

    usage = raw["usage"]
    assert all(k in usage for k in [
        "prompt_tokens", "completion_tokens", "cost"
    ])
    assert raw.get("provider")

    old = json.loads(
        (DEV / "results" / f"{eid}.json").read_text()
    )["annotation"]

    assert set(old) == set(annotation)
    assert set(old["privacy"]) == set(annotation["privacy"])

    saved = {
        "annotation_source": "judge",
        "model": MODEL,
        "provider": raw["provider"],
        "annotation": annotation,
        "raw_response": raw,
        "usage": usage,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(time.monotonic()-started, 2),
        "eligible_for_final_analysis": False
    }

    with destination.open("x") as f:
        json.dump(saved, f, indent=2, ensure_ascii=False)

    print("PASS:", doc, usage,
          "seconds:", saved["elapsed_seconds"], flush=True)

print("PASS: Smoke test complete")
