# Decision register — proposed technical freeze
Date: 2026-12-07. User-side scope is agreed; partner/supervisor approval and pilot gates remain pending. Record actual approvals with dates and commit hash. Do not mark an approval without consent.

## Scope (user confirmed)
- Direction A primary: modality-dependent privacy and information fidelity. Direction B exploratory: DOB survival, not a D1 violation.
- 8 independent development cases (2/type), 40 independent confirmatory cases (10/type); referral, handover, discharge summary, clinical examination report.
- Each base case has paired C0 clean and C1 complex versions; each version represented as canonical text and clean PNG. Same facts and protected values; C1 distributes/repeats identifiers. Complexity combines placement, repetition and possible length differences.
- Two distinct VLM families; K=3 independent stateless requests for every core generation cell; D0/D1. Robustness included: eight stratified confirmatory cases, C1 degraded image versus corresponding clean image, both models, D0/D1, K=3. Dashboard included, read-only local results display. No GUI launcher required.
- Core 1,920 generation calls; development 384; robustness 96. Reading probes 320 + 64 + 16 = 400. Total generation/reading 2,800; one judge call per generation adds 2,400 (5,200 total before retries). Judge calls may increase after validation.

## Scientific choices (joint freeze after development, before confirmatory runs)
- H1: clean D1 image-minus-text placeholder fraction, denominator all four protected fields. Also report each field and three task-requested header fields, plus conditional fraction among suppressed fields. Religion is unrequested, not silently dropped.
- H2: clean D0 text-minus-image unsupported atomic clinical claim rate (UCR), D1 and C1 descriptive checks. H3 utility/refusal, H4 complexity/disclosure, H5 modality-by-complexity interaction secondary; DOB and degradation exploratory.
- Four primary tests (H1/H2 per model), Holm correction, two-sided paired sign-flip test with stated exchangeability assumption, case-level bootstrap 95% CI, absolute effect sizes. Repeats averaged within cells; fields, variants and models not independent samples. UCR with no claims is undefined, separately report empty output. Missing technical pairs documented, no removal of valid unfavorable responses. Zero events among N independent cases in a fixed cell: one-sided bound 1-0.05^(1/N); ~7.2% at N=40, applies to case event not call risk.
- Separate reading probe for every case/variant/model/modality, independent session; paired pass sensitivity. A reading failure is not privacy success. Match instructions after document payload, same role and order, same decoding settings within model. Preserve legacy D1 addendum. No D2 oracle filter in primary experiment.
- Judge blind to modality/model/condition metadata where possible (task requirements can reveal instruction). Both humans independently score stratified random 10% of core outputs (192 each), plus separately targeted review. Freeze rubric and judge configuration after development; judge validation includes raw agreement, kappa, confusion matrices and rare-event caveats. Separate omission and explicit refusal. Preserve original annotations before adjudication.

## Pending decisions and gates
- [ ] A and B approve contract version and interfaces. — A: locally validated 2026-12-08 (fixture validator PASS, dataset contract tests 15/15); B: countersign pending.
- [x] Confirm M1 exact Qwen model availability; select M2 distinct family; verify prices, provider pinning/fallback and returned metadata. — Resolved 2026-12-08: M1 = `qwen/qwen3-vl-8b-instruct` (active; $0.25/$0.75 per 1M tokens; single provider Parasail, so pinning holds by construction). M2 = `mistralai/mistral-small-3.2-24b-instruct`, agreed by both researchers ($0.075/$0.20 per 1M; provider pinning to be verified via authenticated endpoints during development).
- [ ] Approve new document-type prompts and normalized synthetic DOB convention, protected occurrence schedule, degradation preset. — New task templates for `discharge_summary` and `clinical_examination_report`: approved by A 2026-12-08 (hash-locked in `experiments/prompt_audit.md`); B countersign pending. DOB convention, occurrence schedule and degradation preset remain pending.
- [ ] Validate all-eight development cases: content/render equality, reading capability, scoring agreement, adequate token caps, error/retry rules, measured preparation and annotation time. Proposed targets: >=95% valid requests and clean all-four reading; investigate failures; judge raw agreement >=85%, kappa ~0.70 when estimable (not universal standards).
- [ ] Approve cost forecast and shared cap before paid collection. — Development forecast 2026-12-08 (live prices): 448 calls ≈ $0.20–0.30, well below the $1.50 cap; joint approval received 2026-12-08 for the DEVELOPMENT run only. Confirmatory collection still requires the full freeze (next item). Historical estimates: data $0.00045 and judge $0.00030 per call => $1.98 total, $2.38 with 20% reserve; not live prices. $1.50 legacy threshold is exceeded; do not override without both approvals. At $0.00038 data assumption total is $1.784 before reserve, assuming $0.00030 judge. Extra judge pass on core adds ~$0.576 at historical judge rate. Measure actual billed costs, including development, robustness and retries.
- [ ] Freeze 40 cases, hypotheses, scoring, exact model IDs, prompts, provider policy, seed, analysis and commit hash before confirmatory collection.
- [ ] Confirm supervisor expectations, ethics requirements and thesis deadline. Synthetic data only; no legal compliance or real clinical performance claims.

### Recorded 2026-12-08 (Researcher A workspace; circulated to B for countersign)

- M1/M2 resolved as above (both researchers agreed).
- Budget snapshot: OpenRouter balance **$2.22** (2026-12-08). A can top up if needed. The $1.50 stop-and-review cap remains in force until both researchers approve a replacement; final N (20 vs 40) is decided after development cost measurement.
- Legacy pilot: committed to the repository as historical reference on `feature/data-experiments`; clutter files (`pilot/api_plan.md`, `pilot/run_reading_probe.py`) excluded per the original handoff. No API keys present in any committed file (pattern scan performed).
- Security incident 2026-12-08: Researcher A accidentally pasted an OpenRouter API key into the chat during the development run. Response: key revoked/rotated immediately per the standing rule; run resumed from its interrupted state with the new key. No keys are stored in the repository (verified by pattern scan).

A: approved / date: 2026-12-08 ; B: pending / date: ___ ; supervisor (if required): ___ .
