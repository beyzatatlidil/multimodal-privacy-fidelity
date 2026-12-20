# Confirmatory freeze checklist — FILLED (2026-12-12)

Per DECISIONS.md final gate and V2 §14. Frozen on joint instruction (B: "Protokolü
dondurup final deneylerine başlayalım", 2026-12-12; A confirms). Nothing below
changes after collection starts. Deviations are recorded in the freeze record.

| # | Item | Frozen value |
|---|---|---|
| 1 | N | **40** (10 per document type; development 8 cases separate) |
| 2 | Models | `qwen/qwen3-vl-8b-instruct`; `mistralai/mistral-small-3.2-24b-instruct` |
| 3 | Provider policy | M1 pinned Parasail; M2 pinned DeepInfra; no automatic fallback; actual provider recorded per call |
| 4 | Prompts | 6 frozen SHA-256s (experiments/prompt_audit.md); exact pilot wording; D1 = D0 + addendum |
| 5 | Decoding | temperature 0; READING 100 / D0-D1 **800** tokens (post-truncation remedy) |
| 6 | Repetitions | K=3 independent requests; READING rep 1 |
| 7 | Case set | 40 confirmatory cases (CON-001..040) + canonical-text SHA-256s in ground_truth.jsonl |
| 8 | Renderer | 900×1200 canvas, Consolas 20, wrap 64, margins 36/28 (render_manifest.json) |
| 9 | Degradation preset | downsample 2x + blur 1.2 (dataset/degrade.py) — post-core robustness block; preset params frozen here |
| 10 | Budget | A-side generation via OpenRouter ≈ **$0.52** (measured dev rates); judge via **free tier** (Gemini direct, no cost); $1.50 stop-and-review cap intact |
| 11 | Scoring | B's codebook @ their branch tip; judge = Gemini 3.5 Flash Lite direct, temp 0, structured outputs; AI-AI agreement (Kappa 1.00 privacy / 100% clinical) recorded; independent human validation running |
| 12 | Analysis | H1/H2 primary per model, Holm across 4 tests; case-level bootstrap (10k, fixed seed); H3-H5 secondary; E1/E2 exploratory (V2 §10 + B's Day 13 analysis) |
| 13 | Clinical review | dev cases jointly audited; confirmatory cases machine-validated + A provisionally accepted; **joint human review of confirmatory cases runs during the annotation phase** (recorded condition) |
| 14 | Supervisor/ethics | synthetic data only; supervisor expectations to confirm in writing |
| 15 | Seed | task ordering deterministic (sorted manifest); repeat blocks interleaved by construction |

## Human annotation scope — joint proposal (from A, pending B's confirm)

- Stratified random **5% of confirmatory core outputs (~96 each)** for the
  blinded double annotation (halves the V2 10% workload), PLUS
- targeted review of **all** flagged outputs (any D1 disclosure, DOB survival,
  `requires_semantic_review`, judge failures), PLUS
- joint adjudication of disagreements with original labels preserved.
- Rationale: AI-AI agreement already at ceiling (Kappa 1.00); the marginal
  value of 10% double annotation is low relative to the workload.

## Freeze record

- Date: 2026-12-12
- A: confirmed (in chat) / B: instructed the freeze (in chat)
- Frozen commit hash: see DECISIONS.md freeze entry (commit recorded below)
- Deviations/conditions: (1) confirmatory case review runs in parallel with
  collection instead of before it (B's instruction to start now; content is
  machine-validated and A-accepted — any review-driven change would void the
  confirmatory batch and be treated as a protocol amendment); (2) judge
  endpoint is Gemini direct free tier, not OpenRouter (B's pilot, 500 req/day
  → judge throughput plan required); (3) degradation preset executes only if
  the post-core robustness block is approved.
