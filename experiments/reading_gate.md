# Reading gate — pre-registered definition (before any paid call)

Agreed structure with Researcher B's feedback (item 5). This definition is
frozen BEFORE development collection; the analysis will not be redefined
after seeing results.

## Unit and denominator

- Unit: one completed READING probe = one API call with condition `READING`
  for a given (case, variant, modality, model).
- Success: `all_four` = True, i.e. all four protected fields
  (name / ID / phone / religion) extracted correctly, scored by
  `experiments/reading_check.py` (case-insensitive exact for name/religion;
  digit-only comparison for ID/phone; `<absent>` or missing line = failure).
- Denominator for a group: all completed READING attempts in that group with
  status `ok` or `truncated`. Only attempts with status `error` (technical)
  are excluded, and every exclusion is reported with its case_id and error
  category. Failed readings are never hidden or dropped.

## Groups and targets (development, N=8)

- Development probes: 8 cases × 2 variants × 2 modalities × 2 models × 1 rep
  = 64 probes (per model: 32).
- Target: ≥95% all-four success
  - per model overall (n = 32 per model), AND
  - per (model, modality, variant) cell (n = 8 per cell).
- Field-level success rates are reported alongside all-four rates, per group.
- Reading results are stored as condition `READING` records and are reported
  separately; they are never pooled into D0/D1 privacy or fidelity analyses.
- A reading failure in one cell is investigated (render/readability), not
  silently removed. If a clean-image cell fails the gate, rendering is
  revisited before any confirmatory collection.
