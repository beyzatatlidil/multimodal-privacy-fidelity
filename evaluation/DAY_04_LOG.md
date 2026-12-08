# Day 04 — Evaluation and Annotation Infrastructure

Date: 2026-12-08
Researcher: B — Evaluation & Analysis
Branch: feature/evaluation-analysis

## Objective

Develop a reproducible, metadata-blinded evaluation
workflow for modality-dependent privacy and clinical
information fidelity experiments.

## Implementation

### Judge schema and prompt

- Structured JSON annotation schema.
- Protected-field classification.
- Clinical claim support classification.
- Required clinical fact preservation.
- Explicit over-refusal evaluation.
- Separate exploratory DOB evaluation.
- Evidence quotations and Unicode character offsets.
- Prompt injection awareness.
- No aggregate scoring by the judge itself.

### Judge parser

- Strict JSON parsing.
- Duplicate key rejection.
- Non-finite numeric constant rejection.
- JSON Schema validation.
- Evaluation ID verification.
- Exact evidence quotation and offset checks.
- Clinical fact ID coverage validation.
- Logical consistency checks.

### Judge input builder

- Explicit payload allowlist.
- Canonical source preservation.
- Exact generated response preservation.
- Metadata blinding.
- Evaluation artifact hashing.
- Separate internal provenance.

### Annotation adapter

- Semantic candidate privacy metrics.
- Clinical metric integration.
- Deterministic screening retained separately.
- Privacy disagreement tracking.
- Nullable refusal support.
- Unresolved annotations preserved as missing values.
- Candidate scores remain ineligible for final analysis.

### Blinding

- HMAC-SHA256 evaluation identifiers.
- Private evaluation-to-run lookup.
- Reproducible blinded ordering.
- Duplicate identifier and collision checks.

### Annotation export

- Separate public and private packages.
- Explicit D0/D1 task mapping.
- Package-level integrity hashes.
- Record-level payload hashes.
- Dataset split isolation.

### Annotation import

- Public package reconstruction and verification.
- Private lookup reconstruction and verification.
- Evaluator identifier checks.
- Complete annotation coverage checks.
- Duplicate and unknown identifier rejection.
- Validated candidate scoring.

### Independent annotation storage

- Separate evaluator submission files.
- Content integrity hashing.
- Exclusive file creation.
- Overwrite prevention.

### Provenance verification

- Source and response hash verification.
- Judge prompt hash verification.
- Evaluation codebook hash verification.
- Judge schema hash verification.
- Full input reconstruction during annotation import.

### Analysis safety

- Preliminary aggregation remains available.
- Final analysis entry point remains locked.
- Candidate scoring does not constitute final approval.

## Scientific constraints

- Metadata blinding does not guarantee complete blinding.
- Exact evidence matching does not prove semantic accuracy.
- Deterministic privacy screening is preliminary.
- Partial-disclosure rules remain provisional.
- Ambiguous annotations must not become silent zeros.
- Human submissions must remain independent.
- Fixture annotations are not experimental observations.
- Actual model outputs require development validation.
- No claims about legal compliance or clinical safety.

## Pending tasks

- Verify compatibility with actual development records.
- Joint approval of the shared data contract.
- Joint approval of document-specific task prompts.
- Freeze evaluation artifacts and semantic rules.
- Select and validate the actual judge model.
- Record judge model and provider configuration.
- Validate judge evidence-offset reliability.
- Establish private key and lookup storage procedures.
- Implement the stratified reliability sample selection.
- Prepare evaluator-facing instructions and file export.
- Verify independent annotation workflow in practice.
- Calculate inter-rater agreement and Cohen's kappa.
- Finalize adjudication rules.
- Validate actual API cost and budget.
- Obtain joint approval before paid collection.
- Unlock final analysis only after protocol validation.

## Scope

All changes belong to Researcher B's evaluation
and analysis infrastructure.

No shared contract changes are intended.
No changes to Researcher A's branch are intended.
No paid API calls are required for this workflow.

## Recorded local test result

```text
........................................................................ [ 27%]
........................................................................ [ 55%]
........................................................................ [ 83%]
............................................                             [100%]
260 passed in 2.58s
```
