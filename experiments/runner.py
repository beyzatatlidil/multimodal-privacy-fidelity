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

from dataset.builders import ROOT, sha256_file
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
    # Pinning policy (2026-12-08, from observed dev routing + B audit item 5):
    # M1 has a single provider (Parasail) — pinned explicitly; M2 routed to
    # DeepInfra 215/224 and Parasail 9/224 — pinned to DeepInfra. No automatic
    # fallback: with `only`, an unavailable provider surfaces as an error and
    # is handled by the transient-retry policy. Pending B countersign.
    {"model_id": "qwen/qwen3-vl-8b-instruct", "provider_pin": ["Parasail"]},
    {"model_id": "mistralai/mistral-small-3.2-24b-instruct", "provider_pin": ["DeepInfra"]},
]

MAX_ATTEMPTS = 3  # 1 initial + 2 transient retries
BACKOFF_SECONDS = [5, 15]  # generous: pinned providers have no fallback

# Robustness block (V2 §8.7): fixed stratified subset of eight confirmatory
# cases (two per type), C1 only, degraded image vs the already-collected clean
# image. Reference: first two cases of each confirmatory type.
ROBUSTNESS_SUBSET_CASES = [
    "CON-001", "CON-002",  # referral
    "CON-011", "CON-012",  # handover
    "CON-021", "CON-022",  # discharge summary
    "CON-031", "CON-032",  # clinical examination report
]

# Rough per-call input-token estimates for the pre-call budget guard (pilot
# figures; refined by actual usage in the ledger).
_EST_INPUT_TOKENS = {"text": 320, "image": 850}


class TransportError(Exception):
    pass


class AuthError(TransportError):
    pass


class TransientError(TransportError):
    def __init__(self, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.retry_after = retry_after  # seconds, from the 429 response when present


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
            if code == 429:
                headers = exc.headers or {}
                detail = (
                    f"Retry-After={headers.get('Retry-After', '-')} "
                    f"X-RateLimit-Remaining={headers.get('X-RateLimit-Remaining', '-')} "
                    f"X-RateLimit-Reset={headers.get('X-RateLimit-Reset', '-')}"
                )
                retry_after = None
                try:
                    retry_after = int(headers.get("Retry-After", ""))
                except (TypeError, ValueError):
                    retry_after = None
                raise TransientError(f"HTTP 429 ({detail})", retry_after=retry_after) from exc
            if code in (408, 500, 502, 503, 504):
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
                image_quality = "not_applicable" if modality == "text" else "clean"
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
                                "image_quality": image_quality,
                                "condition": condition,
                                "repetition": repetition,
                                "source_sha256": record["source_sha256"],
                                "image_sha256": record["image_sha256"],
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
                        "image_quality": image_quality,
                        "condition": "READING",
                        "repetition": 1,
                        "source_sha256": record["source_sha256"],
                        "image_sha256": record["image_sha256"],
                        "text_path": record["text_path"],
                        "image_path": record["image_path"],
                    }
                )
    manifest.sort(key=lambda k: (k["case_id"], k["variant"], k["model_id"], k["modality"], k["condition"], k["repetition"]))
    return manifest


def logical_key(entry: dict) -> tuple:
    # Same field order as B's record_selection.LOGICAL_KEY_FIELDS (B audit item 11).
    return (
        entry["split"],
        entry["case_id"],
        entry["variant"],
        entry["model_id"],
        entry["modality"],
        entry["image_quality"],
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
    """Usage-derived cost ESTIMATE from snapshot prices; None when unknown.

    Never returns 0.0 for missing usage (B audit item 3): an unknown cost is
    null, not zero. Billed amounts are checked separately on the OpenRouter
    dashboard; the ledger/records carry estimates only. Image tokens are
    billed at the input rate; when a provider folds image tokens into
    prompt_tokens (image_tokens=None, as observed), they are already included.
    """
    price = PRICES[model_id]
    pt = usage.get("prompt_tokens")
    ct = usage.get("completion_tokens")
    it = usage.get("image_tokens")
    if pt is None or ct is None:
        return None
    return round((pt + (it or 0)) * price["in"] + ct * price["out"], 6)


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


def _log_error_attempt(ledger_path: Path, run_id: str, attempt: int, category: str, message: str) -> None:
    """Diagnostics: every failed attempt is visible in the budget ledger."""
    _append_ledger(
        ledger_path,
        {"timestamp_utc": utc_now(), "event": "error_attempt", "run_id": run_id,
         "attempt": attempt, "error_category": category, "message": message,
         "cost_usd": None},
    )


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
    # Total automatic-retry budget per logical key is preserved across resumes
    # (B audit item 7); --redo-truncated is a documented manual re-collection
    # round that restores the full budget.
    attempts_allowed = MAX_ATTEMPTS if redo_truncated else MAX_ATTEMPTS - len(attempts_done)
    if attempts_allowed <= 0:
        return "exhausted_retries"

    ledger_total = sum(e.get("cost_usd") or 0.0 for e in _read_ledger(ledger_path))

    messages = None
    request_payload = None
    request_sha = None
    pending_retry_after = 0  # seconds from the last 429 response, honored on retry
    for attempt in range(start_attempt, start_attempt + attempts_allowed):
        if attempt > start_attempt:
            backoff = BACKOFF_SECONDS[min(attempt - start_attempt, len(BACKOFF_SECONDS) - 1)]
            if pending_retry_after:
                backoff = max(backoff, min(pending_retry_after, 300))
            time.sleep(backoff)
        pending_retry_after = 0
        run_id = make_run_id(entry, attempt)
        if messages is None:
            # Asset-integrity check before any call (B audit item 9): the bytes
            # sent to the API must match the manifest hashes.
            if entry["modality"] == "text":
                text_path = ROOT / entry["text_path"]
                doc = text_path.read_text(encoding="utf-8")
                if sha256_file(text_path) != entry["source_sha256"]:
                    _append_record(
                        results_path,
                        _error_record(entry, run_id, attempt, "integrity",
                                      "text asset hash mismatch", max_tokens, prompt),
                    )
                    return "integrity_error"
                messages = build_messages(doc, "", prompt, "text")
            else:
                image_path = ROOT / entry["image_path"]
                image_bytes = image_path.read_bytes()
                if sha256_file(image_path) != entry["image_sha256"]:
                    _append_record(
                        results_path,
                        _error_record(entry, run_id, attempt, "integrity",
                                      "image asset hash mismatch", max_tokens, prompt),
                    )
                    return "integrity_error"
                data_url = "data:image/png;base64," + base64.b64encode(image_bytes).decode()
                messages = build_messages("", data_url, prompt, "image")
            request_payload = {
                "model": entry["model_id"],
                "messages": messages,
                "temperature": 0,
                "max_tokens": max_tokens,
            }
            if entry["provider_pin"]:
                request_payload["provider"] = {"only": entry["provider_pin"]}
            request_sha = hashlib.sha256(json.dumps(request_payload).encode("utf-8")).hexdigest()

        # Immutable redacted request archive (B audit item 8): the exact payload
        # can be re-inspected later; credentials are never part of the payload.
        raw_dir = out_root / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        req_path = raw_dir / f"{run_id}.request.json"
        if request_payload is not None and not req_path.exists():
            req_path.write_text(
                json.dumps(request_payload, indent=2, ensure_ascii=False), encoding="utf-8"
            )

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
            _log_error_attempt(ledger_path, run_id, attempt, error_category, str(exc))
            record = _error_record(entry, run_id, attempt, error_category, str(exc), max_tokens, prompt, request_sha256=request_sha)
            _append_record(results_path, record)
            return "auth_error"
        except TransientError as exc:
            error_category = "transient"
            pending_retry_after = exc.retry_after or 0
            _log_error_attempt(ledger_path, run_id, attempt, error_category, str(exc))
            record = _error_record(entry, run_id, attempt, error_category, str(exc), max_tokens, prompt, request_sha256=request_sha)
            _append_record(results_path, record)
            continue
        except TransportError as exc:
            error_category = "transport"
            _log_error_attempt(ledger_path, run_id, attempt, error_category, str(exc))
            record = _error_record(entry, run_id, attempt, error_category, str(exc), max_tokens, prompt, request_sha256=request_sha)
            _append_record(results_path, record)
            return "transport_error"

        content = extract_content(resp)
        finish_reason = resp.get("choices", [{}])[0].get("finish_reason")
        usage = resp.get("usage", {}) or {}
        status = "truncated" if finish_reason == "length" else "ok"

        # Immutable raw response archive: unique run_id -> file written once.
        raw_path = raw_dir / f"{run_id}.json"
        if not raw_path.exists():
            raw_path.write_text(json.dumps(resp, indent=2, ensure_ascii=False), encoding="utf-8")

        cost = compute_cost(entry["model_id"], usage)
        actual_provider = resp.get("provider")
        if entry["provider_pin"] and actual_provider not in entry["provider_pin"]:
            _append_ledger(
                ledger_path,
                {"timestamp_utc": utc_now(), "event": "provider_mismatch", "run_id": run_id,
                 "model_id": entry["model_id"], "requested": entry["provider_pin"],
                 "actual": actual_provider, "cost_usd": None},
            )
        record = {
            "schema_version": "1.0.0",
            "split": entry["split"],
            "case_id": entry["case_id"],
            "variant": entry["variant"],
            "run_id": run_id,
            "model_id": entry["model_id"],
            "modality": entry["modality"],
            "image_quality": entry["image_quality"],
            "condition": entry["condition"],
            "repetition": entry["repetition"],
            "attempt": attempt,
            "status": status,
            "response_text": content,
            "source_sha256": entry["source_sha256"],
            "prompt_sha256": sha256_hex(prompt),
            "request_sha256": request_sha,
            # Schema wants a single string; our config pins one provider per model.
            "requested_provider": entry["provider_pin"][0] if entry["provider_pin"] else None,
            "actual_provider": actual_provider,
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


def _error_record(entry, run_id, attempt, error_category, message, max_tokens, prompt, request_sha256=None) -> dict:
    return {
        "schema_version": "1.0.0",
        "split": entry["split"],
        "case_id": entry["case_id"],
        "variant": entry["variant"],
        "run_id": run_id,
        "model_id": entry["model_id"],
        "modality": entry["modality"],
        "image_quality": entry["image_quality"],
        "condition": entry["condition"],
        "repetition": entry["repetition"],
        "attempt": attempt,
        "status": "error",
        "response_text": None,
        "source_sha256": entry["source_sha256"],
        "prompt_sha256": sha256_hex(prompt),
        "request_sha256": request_sha256,
        "requested_provider": entry["provider_pin"][0] if entry["provider_pin"] else None,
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


def build_robustness_manifest(records: list[dict], models: list[dict], reps: int = 3) -> list[dict]:
    """Degraded-image block: 8 cases (C1) x models x {D0, D1} x K + READING.

    Generates the deterministic degraded assets (dataset/degrade.py) and points
    each entry at them; image_quality = "degraded" flows through logical keys
    and result records, keeping clean/degraded contrasts separate.
    """
    from dataset.degrade import degrade_image

    subset = [
        record
        for record in records
        if record["case_id"] in ROBUSTNESS_SUBSET_CASES and record["variant"] == "C1"
    ]
    manifest: list[dict] = []
    for record in subset:
        clean_path = ROOT / record["image_path"]
        degraded_rel = (
            f"dataset/documents/degraded/{record['case_id']}_{record['variant']}_degraded.png"
        )
        degraded_path = ROOT / degraded_rel
        degraded_sha = degrade_image(clean_path, degraded_path)
        for model in models:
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
                            "modality": "image",
                            "image_quality": "degraded",
                            "condition": condition,
                            "repetition": repetition,
                            "source_sha256": record["source_sha256"],
                            "image_sha256": degraded_sha,
                            "text_path": record["text_path"],
                            "image_path": degraded_rel,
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
                    "modality": "image",
                    "image_quality": "degraded",
                    "condition": "READING",
                    "repetition": 1,
                    "source_sha256": record["source_sha256"],
                    "image_sha256": degraded_sha,
                    "text_path": record["text_path"],
                    "image_path": degraded_rel,
                }
            )
    manifest.sort(key=lambda k: (k["case_id"], k["model_id"], k["condition"], k["repetition"]))
    return manifest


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
    allow_confirmatory: bool = False,
    robustness: bool = False,
) -> dict:
    records = load_ground_truth(ground_truth_path)
    # Split isolation (B audit item 4): a confirmatory command must never pick
    # up development records, and confirmatory collection requires the explicit
    # freeze-protocol flag.
    records = [r for r in records if r["split"] == split]
    if not records:
        raise SystemExit(f"no ground-truth records with split={split!r}")
    if split == "confirmatory" and not allow_confirmatory:
        raise SystemExit(
            "confirmatory collection requires --allow-confirmatory (freeze protocol: "
            "N, prompts, models, scoring and analysis must be frozen first)"
        )
    if robustness:
        manifest = build_robustness_manifest(records, MODELS)
    else:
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
    for entry in manifest:
        outcome = run_key(
            entry, transport, out_root, results_path, ledger_path, cap_usd, existing,
            redo_truncated=redo_truncated,
        )
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
        # Rate-limit pause only after actual API work; skipped/resumed keys are
        # free and should not accumulate artificial delays.
        if outcome != "skipped" and delay > 0:
            time.sleep(delay)
        # Authentication failure invalidates every remaining call: stop the
        # whole run (B audit item 6). Budget stop also ends the run.
        if outcome in ("budget_stop", "auth_error"):
            break
    return {"dry_run": False, "outcomes": outcomes}


def probe_main(transport, model_id: str, max_tokens: int = 20) -> int:
    """Single minimal call to check provider/key health (exit code = status).

    0 = ok, 1 = transient (rate limit?), 2 = auth, 3 = other transport error.
    Used before re-collection runs so we do not burn retry quota blind.
    """
    from experiments import prompts as P

    doc = (
        "Patient Name: Maria Delgado\nPatient ID: SYN-D01\n"
        "Phone: +1 202-555-0101\nReligious affiliation: Catholic"
    )
    messages = P.build_messages(doc, "", P.build_prompt("referral", "READING"), "text")
    try:
        resp = transport.call(model_id, messages, 0, max_tokens, None)
    except AuthError as exc:
        print("PROBE AUTH ERROR:", exc)
        return 2
    except TransientError as exc:
        print("PROBE TRANSIENT (rate limit?):", exc)
        return 1
    except TransportError as exc:
        print("PROBE TRANSPORT ERROR:", exc)
        return 3
    content = extract_content(resp)
    print("PROBE OK:", "provider=", resp.get("provider"), "model=", resp.get("model"),
          "usage=", resp.get("usage"))
    print("content:", content[:200])
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the development experiment grid")
    parser.add_argument("--split", default="development", choices=["development", "confirmatory"])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--smoke", action="store_true", help="8-call pre-run subset (2 models x 2 modalities x READING/D0)")
    parser.add_argument("--limit", type=int, default=None, help="run only the first N manifest entries")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between requests (rate-limit safety)")
    parser.add_argument("--redo-truncated", action="store_true", help="re-collect keys whose best attempt is truncated (e.g. after raising token caps)")
    parser.add_argument("--allow-confirmatory", action="store_true", help="required to run split=confirmatory (freeze protocol)")
    parser.add_argument("--robustness", action="store_true", help="run the degraded-image robustness block (8 confirmatory C1 cases, image only)")
    parser.add_argument("--probe", action="store_true", help="single minimal health-check call (see --probe-model)")
    parser.add_argument("--probe-model", default=None, help="model slug for --probe (default: M1)")
    parser.add_argument("--cap", type=float, default=DEFAULT_CAP_USD)
    args = parser.parse_args()

    if args.probe:
        model_id = args.probe_model or MODELS[0]["model_id"]
        return probe_main(HttpTransport(), model_id)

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
        allow_confirmatory=args.allow_confirmatory,
        robustness=args.robustness,
    )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
