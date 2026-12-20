# Technical Delivery Status

Date: 2026-12-20
Branch: integration/combined-project

## Completed

- 40 independent synthetic confirmatory cases
- 1,920 core generation outputs
- 96 robustness generation outputs
- 2,016 matched judge annotations
- 336/336 successful reading probes
- Primary and secondary provisional analyses
- Reading-pass sensitivity analysis
- Interactive research dashboard
- Portable aggregate result bundle
- Combined Researcher A and B code
- Integration regression run: 707 passed, 1 skipped

## Reproduction

From the repository root:

    python -m analysis.provisional_confirmatory
    PYTHONPATH=. python tools/run_confirmatory_reading.py
    python -m streamlit run dashboard/provisional_app.py

The analysis commands require the local experiment backups.
The dashboard can also read the bundled aggregate reports.

## Scientific limitations

Results remain provisional, not fully validated confirmatory findings.

Strict evidence re-anchoring passed for 833/2016 judge
annotations. The remaining 1183 failed strict validation.

Human validation used a limited development-stage subset.
Claim-level alignment and human-judge reliability remain limited.

The complete-repetition and provisional label-based
analysis approach was approved after data collection.

Reading success does not establish semantic judge validity.

Final protocol approval and supervisor review remain required.
No additional paid API execution is included.
