# Day 09 — Human Annotation Infrastructure

Date: 2026-12-10
Researcher: B — Evaluation & Analysis
Branch: feature/evaluation-analysis

## 1. Objectives

- Audit the available development experiment records.
- Prepare a reproducible blinded annotation sample.
- Implement an independent human annotation workspace.
- Establish annotation validation and persistence mechanisms.
- Verify compatibility with the existing evaluation pipeline.

## 2. Development Data Audit

- Total experiment attempts: 459
- Selected valid records: 423
- Excluded attempts: 36
  - Error attempts: 11
  - Truncated responses: 25
- D0 generation records: 167
- D1 generation records: 192
- Reading records: 64
- Eligible core generation records: 359

Development findings remain preliminary.

## 3. Annotation Sampling

- Sampling method: stratified random sampling
- Development sampling seed: 20261210
- Target sampling fraction: 10%
- Selected records: 36
- Available strata: 62
- Uncovered strata: 26

The sampling procedure was checked for reproducibility
and input-order invariance.

The development sample is provisional and must not be
treated as the confirmatory annotation sample.

## 4. Blinded Annotation Packages

Four document groups were prepared:

| Document type | Records |
|---|---:|
| Clinical examination report | 11 |
| Discharge summary | 8 |
| Handover | 7 |
| Referral | 10 |
| Total | 36 |

Public annotation packages are separated from private
record bindings and blinding metadata.

Model and modality identifiers are withheld from
annotators. Task requirements may indirectly reveal
the experimental condition; complete condition
blinding is therefore not claimed.

Private binding material is excluded from version control.

## 5. Human Annotation Workspace

A local browser-based annotation workspace was developed.

Components:

- annotation_tool/__init__.py
- annotation_tool/backend.py
- annotation_tool/server.py
- annotation_tool/index.html
- tests/annotation_tool/test_backend.py

Implemented functionality:

- Document group and record navigation
- Canonical source and generated response inspection
- Protected information assessment
- Atomic clinical claim assessment
- Clinical fact preservation assessment
- Date of birth assessment
- Explicit over-refusal assessment
- Evidence selection with Unicode-aware offsets
- Backend annotation validation
- Local draft persistence
- Validation progress tracking
- Backup and restore
- Package-level submission
- Evaluator-specific storage
- Submission completeness checks
- Prevention of submission overwriting

Restored annotations require revalidation.

The interface uses a three-panel academic workspace
with document navigation, source inspection and
structured assessment panels.

## 6. Verification Results

| Verification | Result |
|---|---|
| Previous automated tests | 523 passed |
| New backend tests | 22 passed |
| New HTTP integration tests | 9 passed |
| Full regression suite | 554 passed |
| Regression execution time | 11.30 seconds |
| Python compilation | Passed |
| Data contract validation | Passed |
| Staged Git whitespace checks | Passed |

Manual browser navigation and annotation interface
checks were reported successful.

The backup restoration operation returned a successful
status message.

## 7. Remaining Verification

- Confirm restored annotation content matches its backup.
- Verify stale validation invalidation after editing
  a previously validated record.
- Verify complete human annotation submission and
  downstream import with controlled test data.
- Expand browser-level regression coverage if needed.

Backend and HTTP tests do not establish complete
browser-level correctness.

## 8. Open Scientific Decisions

- Resolve truncated development responses.
- Resolve provider consistency and model configuration.
- Complete joint annotation codebook approval.
- Review clinical fact atomicity and development cases.
- Finalize joint feasibility and budget approval.
- Freeze the confirmatory experimental configuration.

## 9. Research Status

- Confirmatory target: N = 40
- Development annotation packages: 36 records
- Completed independent human annotations: 0
- Confirmatory execution: not approved or initiated
- Additional API expenditure on Day 09: USD 0.00

No confirmatory statistical conclusions are claimed.

## 10. Next Steps

- Complete remaining annotation workspace verification.
- Obtain joint approval of the annotation protocol.
- Begin independent development annotations.
- Assess inter-annotator agreement.
- Prepare the confirmatory evaluation workflow.

## 11. Follow-up Verification — 2026-12-11

- Full regression suite: 566 passed.
- Regression execution time: 27.15 seconds.
- Browser-level integration coverage expanded.
- Stale validation invalidation tested.
- Backup and restore tested.
- Independent submissions tested.
- Strict import and provenance tested.
- Synthetic inter-annotator comparison tested.
- Git whitespace checks passed.

### Updated Development Audit

Source experiment commit: 690ee9d

- Total attempts: 663
- Logical keys: 448
- Valid logical keys: 426
- Unresolved logical keys: 22
- Valid coverage: 95.09%
- Missing text records: 18
- Missing image records: 4
- All unresolved keys belong to Qwen D0.

### Evaluation Freeze

Prepared research/EVALUATION_FREEZE_PROPOSAL.md.

Status: PROPOSED — Joint approval pending.

Technical annotation infrastructure is ready
for controlled development annotation.

Real human agreement and judge agreement
have not yet been measured.

Confirmatory execution remains unauthorized.

### Next Checkpoint

- Commit and push remaining local changes.
- Obtain joint annotation protocol approval.
- Resolve differential development missingness.
- Begin independent development annotation.
- Measure human and judge agreement.
- Finalize feasibility and confirmatory freeze.
