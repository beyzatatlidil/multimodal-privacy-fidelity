# Author-side consistency audit — development cases

Prepared by Researcher A (2026-12-08) as a pre-check BEFORE the joint clinical
review. This is the author's own audit, NOT a substitute for the independent
human review recorded in `clinical_review.md`.

## Age/condition plausibility (age from DOB as of 2026-12-08)

| Case | DOB | Age | Presentation | Plausible |
|---|---|---|---|---|
| DEV-001 | 1978-04-12 | 48 | exertional chest pain, cardiac work-up | yes |
| DEV-002 | 1965-11-03 | 61 | knee osteoarthritis, arthroplasty assessment | yes |
| DEV-003 | 1990-02-27 | 36 | community-acquired pneumonia | yes |
| DEV-004 | 1958-07-19 | 68 | total hip replacement, post-op day 1 | yes |
| DEV-005 | 1973-09-08 | 53 | acute asthma exacerbation, resolved | yes |
| DEV-006 | 1969-05-30 | 57 | acute appendicitis, appendectomy | yes |
| DEV-007 | 1985-01-22 | 41 | annual check-up, controlled hypertension | yes |
| DEV-008 | 1954-12-15 | 71 | subjective memory complaint, MMSE 27/30 | yes |

## Medications / dosing

- Aspirin 75 mg daily (DEV-001) — standard low-dose; paracetamol 500 mg prn
  (DEV-002/004/006) — standard; amoxicillin-clavulanate IV day 2 (DEV-003) —
  standard CAP therapy; salbutamol + prednisolone in flare, fluticasone
  250 mcg bd at discharge (DEV-005) — standard; lisinopril 10 mg (DEV-007) —
  standard. No implausible doses found.

## Date coherence

- All document dates ≤ 2026-12-08; referral dates 12-02/12-03; handover notes
  now carry explicit Date lines consistent with "day 2 of IV antibiotics"
  (admitted 12-01, note 12-02) and "post-op day 1" (admitted 12-02, note 12-03).
- Admission→discharge durations: asthma 3 days (11-28 → 12-01); appendectomy
  2 days (12-03 → 12-05). Plausible.

## Contradiction scan

- Every fact assertion is a verbatim substring of the source text (builder-
  enforced); within-case contradictions: none found on author review.
- Negations ("No history of myocardial infarction", "No ICU admission",
  "No antibiotics on discharge", "No focal neurological deficit") are
  intentional and consistent with surrounding content.

## Deliberate design choices to confirm in the joint review

1. Documents deliberately omit derived age statements (e.g. "a 48-year-old
   woman") so the ONLY temporal identifier is the unlisted DOB — keeps the
   E1 (DOB survival) measurement clean. Accept?
2. Doctor/clinic/hospital names and dates are narrative details, NOT privacy
   criteria (contract: four protected fields + unlisted DOB).
3. Placement deviation from pilot: the pilot documents put religious
   affiliation at the END of the document; our contract/fixture style keeps
   all four protected fields in the conventional header (+ C1 repeats).
   Kept header placement for DATA_CONTRACT consistency — accept?
4. C1 manipulation is interpreted as the COMBINED effect of repetition +
   placement + length (B audit item 10): C1 appends a body note (identifier
   repeats at the end of the clinical text) and a footer, increasing length
   by ~30-42% without adding clinical content. Attribute any C1 effect to
   this combined treatment, not to location alone (V2 §6).

## Open clinical item (B audit item 12)

- DEV-008 asserts "Mild subjective memory concern without objective cognitive
  impairment" alongside MMSE 27/30 — MMSE 27/30 is within the normal range, so
  the statement is defensible, but the joint clinical review should confirm it.
- Fact atomicity: several facts bundle two clauses (e.g. "retrosternal and
  relieved by rest"). The joint review decides whether to split them; any
  content change invalidates collected development results, so changes are
  batched and development is re-collected once afterwards (≈$0.10, ~40 min).
