# Confirmatory run report — 2026-12-14 (in progress: 2233/2240)

Frozen protocol commit `3ea43c3`. Run on OpenRouter with pins active.

## State (2,307 attempt records, all schema-valid)

- Completed keys: **2,233/2,240** (2,232 `ok` + 1 `truncated`).
- Incomplete keys: **7** — all `mistralai/.../image`, each with 3 failed
  attempts, all `HTTP 429` (DeepInfra rate limit at the end of the run):
  - CON-003 C0 mistral image READING r1
  - CON-010 C0 mistral image D0 r3 / D1 r2 / D1 r3
  - CON-033 C1 mistral image D0 r1 / D0 r3 / READING r1
- Error records: 74, all transient 429 (retries succeeded elsewhere).
- Truncated record (valid outcome, kept): CON-027 C0 qwen text D0 r3 (800 cap).
- Cost: confirmatory ledger cumulative **$0.5284**; dev $0.1093; total ≈ $0.638.

## Reading gate (split=confirmatory)

- qwen: all cells 100% PASS (160/160 all-four).
- mistral text: 100% PASS (80/80).
- mistral image: 78/80 completed (the 2 missing probes are CON-003 C0 and
  CON-033 C1, among the 7 pending keys) — all completed probes 100%.

## Next step (retry the 7 keys)

The 7 keys have exhausted their automatic attempt budget (3), so a plain rerun
would report `exhausted_retries` without calling. Use the documented manual
re-collection round:

```powershell
.\.venv\Scripts\python.exe -m experiments.runner --probe --probe-model mistralai/mistral-small-3.2-24b-instruct
.\.venv\Scripts\python.exe -m experiments.runner --split confirmatory --allow-confirmatory --redo-truncated --delay 10
```

Expected: 7 calls, ~1–2 min, `{"ok": 7}`. If 429 persists, wait 15–30 min and retry.
