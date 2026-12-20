# MPF — Provisional confirmatory-data analysis add-on

This package adds three files. It does not replace the original dashboard,
final-analysis guard, dataset, judge annotations, or prior reports. It makes the
post-collection provisional label-based analysis reproducible.

## Run from Thesis_Starter_Pack

```bash
cd ~/Desktop/Thesis_Starter_Pack
unzip -n ~/Downloads/MPF_PROVISIONAL_ANALYSIS_UPDATE.zip
source .venv/bin/activate
PYTHONPATH=. python tests/analysis/test_provisional_confirmatory.py
python -m analysis.provisional_confirmatory
python -m streamlit run dashboard/provisional_app.py
```

The analysis reads the original local backup directory by default and writes a
new timestamped `provisional_release_*` directory there, with report.json,
primary.csv, cell_summaries.csv and secondary_contrasts.csv. Never overwrite an
existing release. The dashboard selects a report from those release directories.
If necessary, use the project's existing dashboard dependencies; install from
dashboard/requirements.txt only if needed.

## Interpretation and governance

* H1/H2: C0, separate models, three complete repetitions in each paired cell,
  mean paired difference, two-sided sign-flip and marginal percentile bootstrap,
  Holm family of four. Fixed seed 20261220 reproduces the provisional run.
* Secondary utility/privacy outcomes retain the existing clinical and semantic
  privacy definitions and mask flagged or ambiguous outcomes. Group means use
  complete case cells. Paired descriptive contrasts include C1 modality,
  complexity, normalized interaction, and C1 image degradation. These are not
  additional confirmatory significance tests.
* Strict evidence sensitivity attempts the existing conservative re-anchoring
  and then the original parser; it does not edit annotations or upgrade judge
  labels to verified semantic truth.
* Primary uncertainty bounds are conditional on extracted labels. On
  guard-flagged, defined metrics, conservatively use the full [0,1] interval.
  Undefined rates remain null. Bounds and complete-case estimates may use
  different case populations. Neither establishes semantic correctness.
* Zero-case-event confidence bounds are provided only if every expected case
  has complete repeat data in that cell and no positive case events.
* Human agreement is reported separately; claim-level alignment and human-AI
  reliability are unresolved. An annotator independence statement is based on
  the researcher report (20 Dec 2026), not independent observation. The team
  reported approval of conservative label-based handling on 20 Dec 2026;
  this does not establish that all pre-collection protocol conditions were met.
* The original design allowed at least one defined repetition in each modality
  for UCR, with complete-cell analysis as sensitivity; the later analysis plan
  uses all three and the team approved retaining that rule after collection.
  Report this timing and discrepancy transparently.
* Reading-pass sensitivity still requires independent validated reading
  assessments; it is not imputed or substituted with privacy labels.
* This update does not disable any existing final-analysis lock. All outputs
  are explicitly provisional. No API calls, no source modifications.

## Validation

Four synthetic unit tests cover complete-repetition rules, contrast direction,
four-test Holm family, and metric masking/undefined claims. The package was
prepared against the uploaded analysis/evaluation/dashboard source archive.
The real 2,016-record dataset is not in the archive, so end-to-end execution
and Streamlit runtime verification must be done on the researcher's Mac.
