# Feasibility gate — status report (Day 6)

Per V2 §9 / DECISIONS pending gates. Development collection completed
2026-12-08; this is the gate review before freezing the confirmatory plan.

| Gate item | Target | Measured | Status |
|---|---|---|---|
| Valid calls after allowed retries | ≥95% | 448/459 = 97.6% (11 errors: 8 placeholder-key auth from smoke, 3 transient — all retried to success) | PASS |
| All-four reading success, clean inputs | ≥95% | 64/64 = 100% (both models, both modalities, C0+C1) | PASS |
| No systemic truncation | investigate failures | 25/448 generation calls truncated at the 400 cap (all D0) | FOUND → fixed |
| Provider behavior documented | record actual | M1: Parasail 224/224; M2: DeepInfra 215 + Parasail 9 | PASS (pins set) |
| Scoring rubric validated | joint | B: evaluation tests green; prompt binding + codebook added | PASS (B side) |
| Real costs measured | yes | $0.099 total; per-cell usage table in development_report.md | PASS |
| Matched content verified | yes | TXT/PNG canonical-source equivalence + hashes + margin scans | PASS |

## Resolution of the truncation finding

D0/D1 generation cap raised 400 → 800 (V2 §8.5 pre-specified remedy; READING
stays 100 — never truncated). **Re-collection completed 2026-12-12: 25/25
truncated keys re-run at the 800 cap, all now have `ok` attempts** (after a
provider-specific 429 outage on Parasail on 2026-12-10, which cleared by
2026-12-12; mistral keys recovered on the same day). Final development state:
448/448 keys with ok attempts, reading 100%, 687 recorded attempts all
schema-valid, total usage-derived cost $0.1093.

## Gate not yet closed — joint items

1. Clinical review of the 8 development cases (form + consistency audit ready).
2. Any content changes from the review → batch into one re-collection round.
3. B countersigns: provider pins (Parasail/DeepInfra), 800-token caps, new
   document-type prompts.
4. Judge model + measured judge cost → N=20 vs N=40 decision.
5. Freeze N, hypotheses, prompts, models, seed, scoring, analysis before
   confirmatory collection (DECISIONS final gate).

Security note: repository-side scans are clean (no keys in working tree or
history; no .env). The exposed key must be revoked on the OpenRouter side and
a fresh key used for all future paid runs.
