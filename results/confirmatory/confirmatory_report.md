# Confirmatory run report — FINAL (2026-12-14)

Frozen protocol commit `3ea43c3`. Run on OpenRouter with pins active.

## Final state (2,316 attempt records, all schema-valid)

- **2,240/2,240 logical keys complete**; every key has an `ok` attempt.
  - 2,240 `ok` records, 75 `error` records (all transient HTTP 429, retried),
    1 `truncated` record (CON-027 C0 qwen text D0 r3; preserved in history).
- The 7 mistral/image keys that had exhausted retries (429) were re-collected
  after DeepInfra recovered (`--redo-truncated`). The same manual round also
  re-collected the single truncated key: its new attempt is `ok`; the original
  truncated attempt remains in the attempt history, and B's selection picks the
  first `ok` attempt (documented protocol condition).
- Cost: confirmatory **$0.53** (usage-derived); dev $0.11; total ≈ **$0.64**.

## Reading gate (split=confirmatory) — ALL PASS

- Both models: 160/160 all-four = 100%, every (model, modality, variant) cell
  40/40 — no missing probes, no technical errors counted in the denominator.

## Handover to evaluation

- Input files: `dataset/ground_truth.jsonl` (split=confirmatory) +
  `results/confirmatory/results.jsonl`.
- B: run `select_valid_attempts` (first `ok` per logical key), judge via
  Gemini 3.5 Flash Lite free tier, human annotation per agreed scope.
- **Handover check (2026-12-14, A's environment, B's pipeline @ 0c900b9):
  2,316 matched attempts -> 2,240 selected (D0 960 / D1 960 / READING 320,
  1,120 per model) -> all privacy-scored without error.**
