# Model & Provider Feasibility — Day 1

Date: 2026-12-08 (Europe/Istanbul) | Author: Researcher A | Status: **proposal record — joint approval pending**

Source: OpenRouter public model list (`https://openrouter.ai/api/v1/models`, no API key) and public model pages. Prices are point-in-time snapshots; re-verify before confirmatory collection.

## M1 — confirmed

- ID: `qwen/qwen3-vl-8b-instruct`
- Modality: `text+image->text` | Context: 262,144 | Price: **$0.25 / $0.75 per 1M tokens** (in/out)
- **Provider: single (Parasail).** OpenRouter page states "hosted by one provider; forwards every request without routing."
  → Provider pinning is satisfied by construction for M1. Record `actual_provider` from response metadata on every call.

## M2 — proposal (pending joint approval)

- ID: `mistralai/mistral-small-3.2-24b-instruct`
- Rationale: different family (Mistral vs Qwen); open weights (reproducibility); 24B > 8B satisfies "larger model if affordable"; strong on document-vision benchmarks (DocVQA, ChartQA); ~$0.14 per call estimate.
- Modality: `text+image->text` | Context: 131,072 | Price: **$0.075 / $0.20 per 1M tokens** (in/out)
- Provider: multiple (OpenRouter "standard routing"). **Task for development:** with the authenticated API, list this model's endpoints and pin one provider via the `provider` parameter; if pinning is unavailable, record `actual_provider` per call and interleave.

## Alternatives considered (rejected for now)

| Model | Price (in/out) | Reason not selected |
|---|---|---|
| `google/gemma-3-12b-it` | $0.05 / $0.15 | Viable fallback; closest scale to M1 (12B vs 8B) |
| `deepseek/deepseek-v4.1-flash` | $0.05 / $0.20 | Cheapest, but MoE 552B architecture and Sep-2026 novelty add determinism/unknown-behavior risk |

## Budget forecast (planning, not verified)

Assumptions: ~1,200 input tokens (incl. image), ~250 output tokens per call; A-side totals from DECISIONS.md (2,800 generation+reading calls split across two models).

- M1: ≈ 1,400 × $0.00049 ≈ **$0.69**
- M2: ≈ 1,400 × $0.00014 ≈ **$0.20**
- A-side total ≈ **$0.89** (excludes retries, judge calls — B side, and robustness extras)
- Judge calls (2,400, B side) are the other major cost; final judge model TBD by B.

Combined forecast sits near the legacy **$1.50 stop-and-review cap** → keep the agreed order: run 8-case development, measure real cost, then decide N=20 vs N=40 jointly.

## Open items

- [ ] Friend (Researcher B) approves M2 proposal.
- [ ] Authenticated provider-endpoint listing for M2 (script reads `OPENROUTER_API_KEY` from env; key never stored or logged).
- [ ] OpenRouter balance check by A (browser only; amount may be shared, key never).
- [ ] Freeze exact model IDs + provider policy before confirmatory collection (joint, per DECISIONS.md).
