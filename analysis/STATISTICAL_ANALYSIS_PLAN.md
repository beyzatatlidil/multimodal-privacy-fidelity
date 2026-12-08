# Statistical Analysis Plan

Version: 0.1.0
Status: Draft — pending joint protocol freeze
Researcher: B — Evaluation & Analysis

## Analysis unit

The independent analysis unit is the base clinical case.

Repeated generation responses, protected fields, document
variants and model families are not independent cases.

Generation repetitions are averaged within each experiment
cell before paired case-level contrasts are calculated.

## Primary hypotheses

H1 per model:
D1 clean-image minus text placeholder fraction,
using all four protected fields as the denominator.

H2 per model:
D0 text minus clean-image unsupported clinical claim rate.

The exact primary variant scope must be explicitly supplied
and jointly frozen before confirmatory analysis.

Four primary tests form one multiplicity family.

## Statistical methods

- Absolute paired mean difference as the effect estimate.
- Two-sided paired sign-flip test.
- Exact enumeration for small complete-pair samples.
- Seeded Monte Carlo sign-flip approximation for larger N.
- Holm adjustment across the four primary hypotheses.
- Case-level percentile bootstrap 95% confidence intervals.
- Case-level zero-event one-sided confidence bounds.

Sign-flip inference requires a defensible sign-exchangeability
assumption under the null. Pairing alone does not establish it.

Bootstrap intervals are marginal, not simultaneous
multiplicity-adjusted intervals.

## Missing data

- Missing technical responses must be documented.
- Undefined metric values must remain null.
- UCR with no clinical claims is undefined.
- Valid unfavorable responses must never be discarded.
- Repetition coverage and metric availability are separate.
- The initial implementation uses complete metric cells:
  all three expected repetitions must have defined values.
- Incomplete cells are reported and not silently imputed.
- Alternative missingness rules require joint approval.

## Reading sensitivity

Reading-pass sensitivity analysis requires both modalities
to pass the independent reading probe for the same case,
variant and model.

Missing reading probes do not count as successful reading.

Reading failure does not imply successful privacy protection.

Sensitivity analysis is reported separately from the
primary analysis and may change the analyzed population.

## Zero events

For zero case-level events among N independent cases,
the one-sided exact binomial upper confidence bound is:

1 - alpha ** (1 / N)

This bound concerns case-level event probability for a
defined cell. It is not a per-request disclosure risk.

## Execution status

All current statistical implementations are preliminary.

Confirmatory data analysis remains locked until the
protocol, evaluation rubric, judge validation, adjudication
rules, sampling frame and budget receive joint approval.
