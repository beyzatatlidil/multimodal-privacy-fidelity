# Judge run handoff — efficiency checklist (A → B, 2026-12-15)

Decision (DECISIONS.md): judge model stays `google/gemini-3.5-flash-lite`;
execution = **OpenRouter standard (sync) paid**, $0.30/$2.50 per 1M tokens.
**Robustness is INCLUDED** — all generation outputs are judged.

## Scope — what gets judged

| Block | Judge-eligible outputs | Notes |
|---|---:|---|
| Confirmatory core D0 | 960 | 40 cases × 2 variants × 2 models × 2 modalities × 3 reps / 2 conditions |
| Confirmatory core D1 | 960 | same |
| Robustness D0 (degraded, C1) | 48 | 8 cases × 2 models × 3 reps |
| Robustness D1 (degraded, C1) | 48 | same |
| **TOTAL** | **2,016** | READING probes (320 + 16) are rule-scored — **not judged** |

Cost estimate: 2,016 × (5,000 in × $0.30/M + 2,438 out × $2.50/M) ≈ **$15.3**.
Balance target ~**16–17 USD** (small buffer only; do not over-top-up).
First verify the 5k/2.4k split from B's 36 dev judge calls' real `usage`.

## 1. Pre-flight (≈10 min)

- [ ] Copy the FRESH files into the DAY_15 folder:
  `dataset/ground_truth.jsonl` (96 records, splits dev+confirmatory) and
  `results/confirmatory/results.jsonl` (**2,471 lines**, includes robustness).
- [ ] Re-run `tools/prepare_confirmatory_gemini.py`; assert the new manifest has
  **2,016 requests** = D0 1,008 (960+48) + D1 1,008 (960+48), and contains
  `image_quality=degraded` (96). If it shows 1,920, the robustness results were
  not copied — fix before continuing.
- [ ] Judge prompts/schema/evaluation-id hashing UNCHANGED (same as validation).
- [ ] `OPENROUTER_API_KEY` = the separate `judge-b` key (env only, never in file).
- [ ] Balance ≥ 16.5 USD; note starting balance.

## 2. Smoke test — 3–5 calls via OpenRouter sync

- [ ] Endpoint: `POST https://openrouter.ai/api/v1/chat/completions`
- [ ] `model: "google/gemini-3.5-flash-lite"`, `temperature: 0`, `max_tokens: 8192`,
  same `messages` (system + user) and same `response_format` JSON Schema.
- [ ] Response JSON parses, schema validates, `evaluation_id` matches,
  `finish_reason == "stop"`, `usage` has prompt/completion tokens **and cost**.
- [ ] Compare 1–2 smoke outputs against the direct-Gemini dev outputs — same
  label structure. If structured output behaves differently, STOP and report.
- [ ] Record actual prompt/completion token split from these calls.

## 3. Parallel runner (replace the sequential 6 s-sleep loop)

- [ ] Async or thread pool, **concurrency 6 → 8–12**; reduce on sustained 429.
- [ ] Retry 429/5xx/timeouts: backoff 2-4-8-16 s + jitter, max 4; honour Retry-After.
- [ ] One output file per `evaluation_id`; write only after schema validation;
  skip existing valid files (idempotent resume); keep failed attempts separate.
- [ ] Record per call: evaluation_id, model, provider (from response), usage,
  cost, timestamp, attempt, finish_reason. Append to a chunk ledger.
- [ ] Do NOT use the batch endpoint.

## 4. Run

- [ ] Chunk 1: 20–25 calls → validate; compute actual average cost/call.
- [ ] Then chunks of ~400: after each chunk print calls done, failures,
  cumulative cost. Stop conditions: 401/402 (auth/balance) or cost > budget.
- [ ] Continue until all 2,016 done; then one retry pass for failed IDs only.
- [ ] Expected wall-clock: ~10–30 min at concurrency 8–12 (paid limit ≈ credit-based).

## 5. Post-run verification (A will cross-check too)

- [ ] 2,016 valid judge records: D0 1,008 + D1 1,008; core 1,920 + robustness 96.
- [ ] 1:1 between manifest `evaluation_id` and selected logical keys; no dups/missing.
- [ ] Schema-valid; ids match; provider recorded; total usage.cost reported.
- [ ] Deliver: judge annotations file(s) + manifest + cost/timing summary.
- [ ] Preserve raw responses; never edit (same immutability rule as A's runs).

## 6. Efficiency notes

- Reuse the already-prepared offline judge requests — only swap the transport.
- Judge the FULL scope in one go (core + robustness); don't split into separate
  model/prompt configs.
- If a handful of items fail schema, retry them individually; don't redo chunks.
- Record `usage.cost` from each response; OpenRouter returns billed cost.
- Keep human validation (HUMAN_VALIDATION_SCOPE.md) parallel on dev only.

After judge: scored records → case-level aggregation → H1/H2 primary (Holm),
H3–H5, E1, E2 (robustness) → tables/figures (analysis/ modules) → thesis.
