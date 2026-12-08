# Day 05 — Statistical Reliability Infrastructure

Researcher: B — Evaluation & Analysis
Branch: feature/evaluation-analysis
Baseline commit: 123d704

## Objective

Develop reproducible sampling, inter-rater reliability,
and adjudication infrastructure for the thesis.

## Stratified sampling

- Proportional stratified random sampling.
- Largest-remainder allocation.
- Seed-dependent deterministic ranking.
- Stratification by model, modality, variant,
  condition and document type.
- Successful selected core responses only.
- Duplicate logical experiment rejection.
- Dataset split isolation.
- Degraded image and reading probe exclusion.
- Explicit reporting of uncovered strata.

The proposed human annotation fraction is 10%.
The same selected responses will be independently
annotated by both researchers.

The final seed, allocation rules and sampling frame
remain subject to joint protocol approval.

## Reliability metrics

- Raw agreement.
- Expected chance agreement.
- Cohen's kappa.
- Nominal confusion matrices.
- Category distributions.
- Explicit missing-pair counts.
- Nullable boolean agreement.
- Undefined kappa preserved as null.
- Ambiguous categorical labels retained.

## Annotation comparison

- Evaluation ID matching.
- Source run matching.
- Evaluator identity separation.
- Provenance consistency checks.
- Protected field agreement.
- Partial disclosure agreement.
- Clinical fact agreement using shared fact IDs.
- DOB agreement.
- Explicit refusal agreement.
- Fixture annotation isolation.

Free-text clinical claims are not automatically
matched using locally assigned claim IDs.

Claim-level reliability remains pending alignment.

## Adjudication

- Rater disagreement detection.
- Missing and uncertain annotation detection.
- Ambiguous-label review.
- Partial-disclosure review.
- Deterministic-semantic disagreement review.
- Stable review identifiers.
- Original annotation preservation.
- No automatic final resolution.

## Statistical limitations

Reliability estimates are preliminary and descriptive.

Repeated responses from the same clinical case
must not be treated as independent observations
for confirmatory statistical inference.

High observed agreement may coexist with low or
undefined kappa under imbalanced category prevalence.

Agreement does not establish semantic correctness.

Matching ambiguous labels indicate categorical
agreement but do not resolve the ambiguity.

## Pending validation

- Joint approval of the exact sampling frame.
- Final selection of N and sampling seed.
- Actual development dataset compatibility.
- Human annotation instructions and timing.
- Independent evaluator workflow in practice.
- Actual judge model and provider validation.
- Claim alignment rules.
- Required versus optional fact reliability reporting.
- Condition-specific reliability reporting.
- Judge versus adjudicated human reference comparison.
- Final adjudication protocol and resolution storage.
- Case-cluster-aware uncertainty estimation.
- Final statistical analysis plan.

## Safety and research scope

- No paid API calls required.
- Synthetic test records only.
- Shared contract unchanged.
- No changes to Researcher A's branch.
- Final analysis remains locked.

## Recorded local validation

Date: 2026-12-08

```text
........................................................................ [ 21%]
........................................................................ [ 43%]
........................................................................ [ 65%]
........................................................................ [ 86%]
............................................                             [100%]
332 passed in 4.56s
```
