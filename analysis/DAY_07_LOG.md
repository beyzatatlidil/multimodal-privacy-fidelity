# Day 07 — Statistical Hypothesis Testing Infrastructure

Researcher: B — Evaluation & Analysis
Branch: feature/evaluation-analysis
Baseline commit: 43b89a8

## Objective

Implement reproducible case-level statistical inference
for modality-dependent privacy and information fidelity.

## Statistical analysis plan

- Independent analysis unit: base clinical case.
- Average generation repetitions within experiment cells.
- Pair text and image metrics within cases.
- Explicit hypothesis-specific document variant scope.
- Four primary hypothesis tests.
- Preliminary complete metric-cell policy.
- Missingness and technical failures remain explicit.

## Implementation

### Paired contrasts

- Independent expected case manifest.
- Complete repetition coverage validation.
- Separate missing, failed and undefined metric records.
- Duplicate logical repetition rejection.
- Explicit contrast direction.
- Case-level aggregation across specified variants.

### Paired sign-flip inference

- Two-sided paired mean statistic.
- Exact sign enumeration for small samples.
- Seeded Monte Carlo approximation for larger samples.
- Plus-one correction for Monte Carlo p-values.
- Explicit sign-exchangeability assumption.

### Multiplicity

- Holm family-wise error-rate correction.
- Fixed planned hypothesis family.
- Undefined tests remain undefined.
- Missing tests do not reduce the planned family size.

### Effect estimation

- Mean and median paired differences.
- Absolute percentage-point difference.
- Case-level percentile bootstrap confidence intervals.
- Positive, negative and zero difference counts.

### Zero-event analysis

- Exact one-sided binomial upper confidence bound.
- Independent case-level events only.
- Unknown events cannot silently become false.

### Supplementary privacy metrics

- All-four placeholder fraction.
- Requested-header placeholder fraction.
- Conditional placeholder fraction.
- Nullable unresolved semantic metrics.
- D0 unrequested disclosure remains separate.

### Reading sensitivity

- Matched text and clean-image reading probes.
- Both modalities must pass for the included case.
- Missing, failed and unresolved probes remain explicit.
- Sensitivity reports do not modify the primary sample.

### Primary hypothesis runner

- Four-test family across two models.
- Hypothesis-specific contrast directions.
- Effect estimates, sign-flip tests and bootstrap intervals.
- Holm-adjusted p-values.
- Explicit missingness and reading sensitivity reports.

## Scientific limitations

- All implementations remain preliminary.
- Exact primary variant scope requires joint approval.
- Complete-cell missingness policy requires joint approval.
- Sign-exchangeability requires scientific justification.
- Bootstrap intervals are marginal, not simultaneous.
- Rare-event bounds concern independent case-level events.
- Actual judge accuracy remains unvalidated.
- Real scoring output normalization remains pending.
- Reading probe normalization remains pending.
- The simulated experiment is not empirical evidence.
- Supplementary privacy labels require frozen definitions.
- API execution and confirmatory analysis remain locked.

## Scope

No paid API calls.
No shared contract changes.
No changes to Researcher A's branch.
No merge into main.

## Recorded local validation

Date: 2026-12-08

Synthetic generation rows: 1920

Synthetic reading rows: 320

Synthetic primary hypothesis tests: 4

API calls: 0

```text
........................................................................ [ 15%]
........................................................................ [ 30%]
........................................................................ [ 45%]
........................................................................ [ 60%]
........................................................................ [ 75%]
........................................................................ [ 90%]
..............................................                           [100%]
478 passed in 6.41s
```
