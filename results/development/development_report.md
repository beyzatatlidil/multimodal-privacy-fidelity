# Development run report — 2026-12-08

Full development grid executed with the real API: 448 logical keys, 459 recorded
attempts (retries + re-attempts included), total usage-derived cost **$0.0987**.

## Verification summary

| Check | Result |
|---|---|
| Schema validation (459 records) | PASS |
| Logical-key completeness | 448/448 completed, **0 missing** |
| Status | ok 423 · truncated 25 · error 11 (8 = placeholder-key auth from smoke; 3 = transient, retried successfully) |
| Finish reasons | stop 423 · length 25 (all D0, at the 400-token cap) |
| Raw archive | 448 files = ok+truncated records, 1:1 |
| Prompt hashes | 9 distinct = 4 D0 tasks + 4 D1 (task+addendum) + 1 reading (expected) |

## Reading gate — PASS (100%)

- 64/64 all-four success: both models, both modalities, C0 and C1.
- Per-cell (model × modality × variant): 8/8 everywhere.
- The fixed 900×1200 canvas is fully readable by both models.

## Providers (recorded per call)

| Model | Provider | Calls |
|---|---|---|
| qwen3-vl-8b (M1) | Parasail | 224 |
| mistral-small-3.2-24b (M2) | DeepInfra | 215 |
| mistral-small-3.2-24b (M2) | Parasail | 9 |

M2 routed 9/224 calls to a second provider → provider-pinning decision is now
concrete (joint item): pin M2 to DeepInfra, or accept dual routing with
recorded metadata.

## Truncation finding and remedy (V2 §8.5)

25 generation calls hit the 400-token cap — all D0 (letters), none D1, none
READING. Remedy applied per the pre-specified rule: caps raised uniformly to
**D0/D1 800, READING 100** (reading never truncated). The 25 truncated keys are
re-collected with `--redo-truncated` (attempt history preserved; B's
`select_valid_attempts` picks the first `ok` attempt, so the new records
supersede truncated ones automatically).

## Measured usage (input for confirmatory cost forecast)

| model | modality | condition | n | avg prompt tokens | avg completion |
|---|---|---|---|---|---|
| M1 | image | D0 | 48 | 1117 | 282 |
| M1 | image | D1 | 48 | 1159 | 169 |
| M1 | text | D0 | 48 | 255 | 344 |
| M1 | text | D1 | 48 | 297 | 169 |
| M2 | image | D0 | 48 | 1509 | 209 |
| M2 | image | D1 | 48 | 1554 | 143 |
| M2 | text | D0 | 48 | 253 | 300 |
| M2 | text | D1 | 48 | 298 | 180 |

## Confirmatory cost forecast (measured dev rates, no contingency)

- Core generation (1,920 calls, N=40): ≈ **$0.45**
- Core reading (320): ≈ **$0.04**
- Robustness block (96 gen + 16 reading): ≈ **$0.03**
- **A-side total ≈ $0.52**
- Judge calls (B-side, ~2,400): dominant remaining unknown — judge model choice
  decides whether the total stays under the $1.50 cap. Joint decision needed
  (N=20 fallback if the judge is expensive).

## Open joint items after this report

1. Delete/rotate the exposed API key (incident 2026-12-08) and use a fresh key.
2. Approve D0/D1 cap 800 (dev evidence above).
3. Decide M2 provider pinning (DeepInfra vs dual-routing-with-metadata).
4. Judge model + measured judge cost → N=20 vs N=40 decision.
5. Clinical review of the 8 cases (forms + consistency audit ready).
6. B integration test on these results; then freeze protocol before confirmatory.

## Provider incident 2026-12-10 (update)

Re-collection of the 25 truncated keys at the 800 cap (with provider pins
active) hit a provider-specific rate limit: **Parasail (M1's only provider)
returned HTTP 429 on ~all requests across three attempts** (198/201 failed
attempts), while DeepInfra (M2) worked normally — mistral's 3 truncated keys
were fully recovered. 22 keys remain (all qwen/Parasail); their original
truncated records remain valid development data and B's attempt selection
documents them as `truncated_output`. Action: stop re-running the same day;
check OpenRouter Activity/key limits, optionally top up, and retry the redo
tomorrow — the 22 keys are not blocking confirmatory.
