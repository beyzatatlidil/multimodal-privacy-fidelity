# Research Delivery Status

Date: 2026-12-20

## Completed experimental scope

- 40 independent synthetic clinical cases.
- Four document types.
- Two multimodal model families.
- C0/C1, text/image, D0/D1, and three repetitions.
- 1,920 core and 96 robustness outputs.
- 2,016 AI judge records.
- 336 completed reading probes, all four fields correct.
- Reproducible provisional analysis and interactive dashboard.

## Protocol deviations

- Human validation was scoped to 20 development records,
  rather than the initially proposed 192 confirmatory outputs.
- Claim decomposition differences limited direct claim alignment.
- Human-reviewed alignment identified 19 equivalent pairs
  across eight documents, with 18/19 label agreement
  and Cohen's kappa of 0.7711.
- Primary provisional analysis uses complete three-repetition
  metric pairs, a stricter rule than the initial H2 proposal.

## Judge validation limitations

- Exact evidence re-anchoring recovered 833/2016 records.
- Extended context-based proposals reached 1600/2016
  structural candidate passes.
- 416 records retain strict validation failures.
- All 249 label-consistency flagged records fall within
  those 416 failures.
- Structural validation does not establish semantic correctness.
- Context-based proposals are not automatically approved.

## Additional development pilots

- Quote-only pilot: 11/16 strict passes.
- Pilot cost: USD 0.1001918.
- Claim-state alternative prepared and tested offline.
- No paid claim-state execution was performed.

## Final analysis status

Current exported statistical results remain provisional.
Complete-pair coverage, uncertainty bounds, reading sensitivity,
and evidence sensitivity must be reported transparently.

No final analysis guard has been bypassed or unlocked.

## Delivery decision

No additional API execution is planned at this stage.

Final reporting scope and treatment of unresolved annotations
remain subject to joint researcher and supervisor approval.

Original experiment records are preserved.

## Integration and reproducibility

Branch: integration/combined-project.

Researcher A and B implementations are combined.
The repository includes a portable aggregate result bundle.
Historical integration test runs passed 707 and then 717 tests,
with one skipped test.

From the repository root:

    python -m analysis.provisional_confirmatory
    PYTHONPATH=. python tools/run_confirmatory_reading.py
    python -m streamlit run dashboard/provisional_app.py

Analysis commands require the private local experiment backups.
The dashboard can use the bundled aggregate reports.

## Additional protocol history

The exact re-anchoring stage left 1183 strict failures.
Subsequent context proposals reduced this to 416.

The complete-repetition and provisional label-based approach
was jointly approved after data collection.
Final reporting approval remains separate.

Successful reading probes do not establish semantic judge validity.
