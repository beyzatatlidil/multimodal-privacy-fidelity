# Provisional Label-Based Analysis Proposal

Date: 2026-12-19
Status: Conditional proposal; final approval pending.

## Rationale

Strict evidence validation failed for all original judge records.
Exact evidence re-anchoring simulations recovered 15/36 development
and 833/2016 confirmatory records.

Whitespace-only normalization recovered no additional development records.

## Additional consistency audit

- Development: 5/36 records flagged.
- Confirmatory: 249/2016 records flagged.
- Confirmatory review items: 601.
- Original annotations remain immutable.

## Proposed handling

- Preserve original annotations and all provenance.
- Treat inconsistent labels and missing required evidence as unresolved.
- Mask affected metrics rather than discarding unrelated metrics.
- Never convert missing or unresolved values into zero.
- Preserve the original complete-repetition analysis rule unless
  a jointly approved amendment explicitly changes it.
- Evaluate uncertainty bounds for H1 and H2.
- Report evidence-verified analyses separately as sensitivity analyses
  with their actual coverage and selection limitations.

## Approval conditions

- Complete independent human annotation.
- Calculate human-human and human-judge agreement on development.
- Review label reliability against the previously agreed criteria.
- Jointly approve annotation handling, missingness, primary variant
  scope and final statistical analysis plan before inference.

Uncertainty bounds are conditional on the extracted annotations;
they are not guarantees of semantic correctness or confidence
intervals.

No additional API execution is authorized.
Final confirmatory analysis remains locked.
