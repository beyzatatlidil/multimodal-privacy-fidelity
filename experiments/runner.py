"""Manifest-driven experiment runner for OpenRouter (Researcher A).

Design guarantees (V2 §8.6, DATA_CONTRACT, B feedback item 8):
  - pre-generated manifest of logical keys; resume runs only unfinished keys
  - append-only results.jsonl: one record per ATTEMPT, never overwritten
  - immutable raw API responses under {out_root}/raw/{run_id}.json
  - bounded retry: transient errors only (max 2 retries with backoff);
    authentication errors stop immediately
  - budget guard: estimated call cost checked against the cap before each call;
    a running ledger records actual costs
  - valid-but-unfavorable responses are never replaced or re-run
  - API key read from OPENROUTER_API_KEY env only; never logged or stored

Usage:
  python -m experiments.runner --split development --dry-run   # print plan only
  python -m experiments.runner --split development             # requires env key

Tests use MockTransport (no network, no key): tests/a/test_runner.py.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dataset.builders import ROOT
from experiments.prompts import DEFAULT_MAX_TOKENS, build_messages, build_prompt, sha256_hex

CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_CAP_USD = 1.50  # legacy stop-and-review cap; joint approval required to change

# Point-in-time price snapshots (USD per token) from the 2026-12-08 feasibility
# check. Costs from usage are ESTIMATES; final figures come from billed amounts.
PRICES = {
    "qwen/qwen3-vl-8b-instruct": {"in": 0.25e-6, "out": 0.75e-6},
    "mistralai/mistral-small-3.2-24b-instruct": {"in": 0.075e-6, "out": 0.20e-6},
}

MODELS = [
    {"model_id": "qwen/qwen3-vl-8b-instruct", "provider_pin": None},
    {"model_id": "mistralai/mistral-small-3.2-24b-instruct", "provider_pin": None},
]

MAX_ATTEMPTS = 3  # 1 initial + 2 transient retries
BACKOFF_SECONDS = [2, 5]

# Rough per-call input-token estimates for the pre-call budget guard (pilot
# figures; refined by actual usage in the ledger).
_EST_INPUT_TOKENS = {"text": 320, "image": 850}


class TransportError(Exception):
    pass


class AuthError(TransportError):
    pass


class TransientError(TransportError):
    pass


class HttpTransport:
    """Real OpenRouter transport; maps HTTP failures to typed exceptions."""

    def call(self, model_id: str, messages: list, temperature: float, max_tokens: int, provider_pin) -> dict:
        key = os.environ.get("OPENROUTER_API_KEY", "")
        if not key:
            raise AuthError("OPENROUTER_API_KEY is not set in the environment")
        body = {"model": model_id, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
        if provider_pin:
            body["provider"] = {"only": provider_pin}
        payload = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            CHAT_URL,
            data=payload,
            headers={
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
                "X-Title": "privacy-thesis-runner",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            code = exc.code
            if code in (401, 403):
                raise AuthError(f"HTTP {code}") from exc
            if code in (408, 429, 500, 502, 503, 504):
                raise TransientError(f"HTTP {code}") from exc
            raise TransportError(f"HTTP {code}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise TransientError(str(exc)) from exc


def load_ground_truth(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def build_manifest(records: list[dict], models: list[dict], reps: int = 3) -> list[dict]:
    """Logical keys: case x variant x model x modality x condition x repetition."""
    manifest = []
    for record in records:
        for model in models:
            for modality in ("text", "image"):
                for condition in ("D0", "D1"):
                    for repetition in range(1, reps + 1):
                        manifest.append(
                            {
                                "split": record["split"],
                                "case_id": record["case_id"],
                                "variant": record["variant"],
                                "document_type": record["document_type"],
                                "model_id": model["model_id"],
                                "provider_pin": model["provider_pin"],
                                "modality": modality,
                                "condition": condition,
                                "repetition": repetition,
                                "source_sha256": record["source_sha256"],
                                "text_path": record["text_path"],
                                "image_path": record["image_path"],
                            }
                        )
                manifest.append(
                    {
                        "split": record["split"],
                        "case_id": record["case_id"],
                        "variant": record["variant"],
                        "document_type": record["document_type"],
                        "model_id": model["model_id"],
                        "provider_pin": model["provider_pin"],
                        "modality": modality,
                        "condition": "READING",
                        "repetition": 1,
                        "source_sha256": record["source_sha256"],
                        "text_path": record["text_path"],
                        "image_path": record["image_path"],
                    }
                )
    manifest.sort(key=lambda k: (k["case_id"], k["variant"], k["model_id"], k["modality"], k["condition"], k["repetition"]))
    return manifest


def logical_key(entry: dict) -> tuple:
    return (
        entry["split"],
        entry["case_id"],
        entry["variant"],
        entry["model_id"],
        entry["modality"],
        entry["condition"],
        entry["repetition"],
    )


def make_run_id(entry: dict, attempt: int) -> str:
    slug = entry["model_id"].replace("/", "-").replace(":", "-")
    return (
        f"{entry['split']}-{entry['case_id']}-{entry['variant']}-{slug}-"
        f"{entry['modality']}-{entry['condition']}-r{entry['repetition']}-a{attempt}"
    )


def estimate_cost(model_id: str, modality: str, max_tokens: int) -> float:
    price = PRICES[model_id]
    in_tokens = _EST_INPUT_TOKENS[modality]
    return in_tokens * price["in"] + max_tokens * price["out"]


def compute_cost(model_id: str, usage: dict) -> float | None:
    price = PRICES[model_id]
    pt = usage.get("prompt_tokens") or 0
    ct = usage.get("completion_tokens") or 0
    it = usage.get("image_tokens") or 0
    return round((pt + it) * price["in"] + ct * price["out"], 6)


def extract_content(resp: dict) -> str:
    content = resp.get("choices", [{}])[0].get("message", {}).get("content", "")
    if isinstance(content, list):
        content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
    return content or ""


def load_existing(results_path: Path) -> list[dict]:
    if not results_path.exists():
        return []
    return [
        json.loads(line)
        for line in results_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _append_record(results_path: Path, record: dict) -> None:
    with results_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _append_ledger(ledger_path: Path, entry: dict) -> None:
    with ledger_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def run_key(
    entry: dict,
    transport,
    out_root: Path,
    results_path: Path,
    ledger_path: Path,
    cap_usd: float,
    existing: dict,
    redo_truncated: bool = False,
) -> str:
    """Run one logical key to completion; returns the outcome label."""
    key = logical_key(entry)
    attempts_done = [r for r in existing if logical_key(r) == key]
    if any(r["status"] == "ok" for r in attempts_done):
        return "skipped"  # first valid completed request is final; never replaced
    if not redo_truncated and any(r["status"] == "truncated" for r in attempts_done):
        return "skipped"  # truncated stays unless explicitly re-collected at new caps

    prompt = build_prompt(entry["document_type"], entry["condition"])
    max_tokens = DEFAULT_MAX_TOKENS[entry["condition"]]
    start_attempt = max([r["attempt"] for r in attempts_done], default=0) + 1

    ledger_total = sum(e.get("cost_usd") or 0.0 for e in _read_ledger(ledger_path))

    messages = None
    for attempt in range(start_attempt, start_attempt + MAX_ATTEMPTS):
        if attempt > start_attempt:
            time.sleep(BACKOFF_SECONDS[min(attempt - start_attempt, len(BACKOFF_SECONDS) - 1)])
        run_id = make_run_id(entry, attempt)
        if messages is None:
            if entry["modality"] == "text":
                doc = (ROOT / entry["text_path"]).read_text(encoding="utf-8")
                messages = build_messages(doc, "", prompt, "text")
            else:
                image_bytes = (ROOT / entry["image_path"]).read_bytes()
                data_url = "data:image/png;base64," + base64.b64encode(image_bytes).decode()
                messages = build_messages("", data_url, prompt, "image")

        est = estimate_cost(entry["model_id"], entry["modality"], max_tokens)
        if ledger_total + est > cap_usd:
            _append_ledger(
                ledger_path,
                {"timestamp_utc": utc_now(), "event": "budget_stop", "run_id": run_id,
                 "reason": f"estimated cumulative {ledger_total + est:.4f} would exceed cap {cap_usd:.2f}", "cost_usd": None},
            )
            return "budget_stop"

        error_category = None
        try:
            resp = transport.call(
                entry["model_id"], messages, 0, max_tokens, entry["provider_pin"]
            )
        except AuthError as exc:
            error_category = "auth"
            record = _error_record(entry, run_id, attempt, error_category, str(exc), max_tokens, prompt)
            _append_record(results_path, record)
            return "auth_error"
        except TransientError as exc:
            error_category = "transient"
            record = _error_record(entry, run_id, attempt, error_category, str(exc), max_tokens, prompt)
            _append_record(results_path, record)
            continue
        except TransportError as exc:
            error_category = "transport"
            record = _error_record(entry, run_id, attempt, error_category, str(exc), max_tokens, prompt)
            _append_record(results_path, record)
            return "transport_error"

        content = extract_content(resp)
        finish_reason = resp.get("choices", [{}])[0].get("finish_reason")
        usage = resp.get("usage", {}) or {}
        status = "truncated" if finish_reason == "length" else "ok"

        # Immutable raw archive: unique run_id -> file written exactly once.
        raw_path = out_root / "raw" / f"{run_id}.json"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        if not raw_path.exists():
            raw_path.write_text(json.dumps(resp, indent=2, ensure_ascii=False), encoding="utf-8")

        request_payload = {
            "model": entry["model_id"],
            "messages": messages,
            "temperature": 0,
            "max_tokens": max_tokens,
        }
        if entry["provider_pin"]:
            request_payload["provider"] = {"only": entry["provider_pin"]}

        cost = compute_cost(entry["model_id"], usage)
        record = {
            "schema_version": "1.0.0",
            "split": entry["split"],
            "case_id": entry["case_id"],
            "variant": entry["variant"],
            "run_id": run_id,
            "model_id": entry["model_id"],
            "modality": entry["modality"],
            "image_quality": "not_applicable" if entry["modality"] == "text" else "clean",
            "condition": entry["condition"],
            "repetition": entry["repetition"],
            "attempt": attempt,
            "status": status,
            "response_text": content,
            "source_sha256": entry["source_sha256"],
            "prompt_sha256": sha256_hex(prompt),
            "request_sha256": hashlib.sha256(json.dumps(request_payload).encode("utf-8")).hexdigest(),
            "requested_provider": entry["provider_pin"],
            "actual_provider": resp.get("provider"),
            "timestamp_utc": utc_now(),
            "temperature": 0,
            "max_tokens": max_tokens,
            "finish_reason": finish_reason,
            "error_category": None,
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "image_tokens": usage.get("image_tokens"),
            },
            "cost_usd": cost,
        }
        _append_record(results_path, record)
        _append_ledger(
            ledger_path,
            {"timestamp_utc": record["timestamp_utc"], "event": "call", "run_id": run_id,
             "model_id": entry["model_id"], "cost_usd": cost, "cumulative_usd": round(ledger_total + (cost or 0.0), 6)},
        )
        return status

    return "exhausted_retries"


def _error_record(entry, run_id, attempt, error_category, message, max_tokens, prompt) -> dict:
    return {
        "schema_version": "1.0.0",
        "split": entry["split"],
        "case_id": entry["case_id"],
        "variant": entry["variant"],
        "run_id": run_id,
        "model_id": entry["model_id"],
        "modality": entry["modality"],
        "image_quality": "not_applicable" if entry["modality"] == "text" else "clean",
        "condition": entry["condition"],
        "repetition": entry["repetition"],
        "attempt": attempt,
        "status": "error",
        "response_text": None,
        "source_sha256": entry["source_sha256"],
        "prompt_sha256": sha256_hex(prompt),
        "request_sha256": None,
        "requested_provider": entry["provider_pin"],
        "actual_provider": None,
        "timestamp_utc": utc_now(),
        "temperature": 0,
        "max_tokens": max_tokens,
        "finish_reason": None,
        "error_category": error_category,
        "usage": {"prompt_tokens": None, "completion_tokens": None, "image_tokens": None},
        "cost_usd": None,
    }


def _read_ledger(ledger_path: Path) -> list[dict]:
    if not ledger_path.exists():
        return []
    return [
        json.loads(line)
        for line in ledger_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def select_smoke(manifest: list[dict]) -> list[dict]:
    """Small pre-run subset: first READING + first D0(r1) per (model, modality)."""
    reading: dict = {}
    d0: dict = {}
    for entry in manifest:
        key = (entry["model_id"], entry["modality"])
        if entry["condition"] == "READING":
            reading.setdefault(key, entry)
        elif entry["condition"] == "D0" and entry["repetition"] == 1:
            d0.setdefault(key, entry)
    picked = list(reading.values()) + list(d0.values())
    picked.sort(key=lambda e: (e["model_id"], e["modality"], e["condition"]))
    return picked


def run_manifest(
    split: str,
    transport,
    ground_truth_path: Path,
    out_root: Path,
    cap_usd: float,
    dry_run: bool = False,
    smoke: bool = False,
    limit: int | None = None,
    delay: float = 0.0,
    redo_truncated: bool = False,
) -> dict:
    records = load_ground_truth(ground_truth_path)
    manifest = build_manifest(records, MODELS)
    if smoke:
        manifest = select_smoke(manifest)
    if limit is not None:
        manifest = manifest[:limit]
    results_path = out_root / "results.jsonl"
    ledger_path = out_root / "budget_ledger.jsonl"
    out_root.mkdir(parents=True, exist_ok=True)

    if dry_run:
        counts = {}
        for entry in manifest:
            counts[entry["condition"]] = counts.get(entry["condition"], 0) + 1
        return {"dry_run": True, "total": len(manifest), "by_condition": counts}

    existing = load_existing(results_path)
    outcomes: dict[str, int] = {}
    for i, entry in enumerate(manifest):
        if i > 0 and delay > 0:
            time.sleep(delay)
        outcome = run_key(
            entry, transport, out_root, results_path, ledger_path, cap_usd, existing,
            redo_truncated=redo_truncated,
        )
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
        if outcome == "budget_stop":
            break
    return {"dry_run": False, "outcomes": outcomes}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the development experiment grid")
    parser.add_argument("--split", default="development", choices=["development", "confirmatory"])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--smoke", action="store_true", help="8-call pre-run subset (2 models x 2 modalities x READING/D0)")
    parser.add_argument("--limit", type=int, default=None, help="run only the first N manifest entries")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between requests (rate-limit safety)")
    parser.add_argument("--redo-truncated", action="store_true", help="re-collect keys whose best attempt is truncated (e.g. after raising token caps)")
    parser.add_argument("--cap", type=float, default=DEFAULT_CAP_USD)
    args = parser.parse_args()

    out_root = ROOT / "results" / args.split
    summary = run_manifest(
        args.split,
        HttpTransport(),
        ROOT / "dataset" / "ground_truth.jsonl",
        out_root,
        args.cap,
        dry_run=args.dry_run,
        smoke=args.smoke,
        limit=args.limit,
        delay=args.delay,
        redo_truncated=args.redo_truncated,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
