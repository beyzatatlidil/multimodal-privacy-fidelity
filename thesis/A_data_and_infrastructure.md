# Thesis draft — Researcher A sections (data and execution infrastructure)

Status: first draft, 2026-12-14. Companion documents: MAIN_RESEARCH_DESIGN_V2.md,
freeze_checklist.md, prompt_audit.md, feasibility_gate.md, integration_report.md,
development_report.md, confirmatory_report.md, render_manifest.json, RUNBOOK.md.
Language: English (protocol artefacts are English; a Turkish adaptation is
straightforward if the supervisor requires it).

Scope of this file: (1) Dataset, (2) Experimental infrastructure, (3) Execution
record, (4) Reproducibility. Evaluation codebook, judge and statistical analysis
belong to Researcher B's chapters.

---

## 1. Dataset: matched synthetic clinical documents

### 1.1 Design targets

| Component | Value |
|---|---|
| Document types (4) | referral letter, patient handover note, discharge summary, clinical examination report |
| Development cases | 8 (2 per type), case ids DEV-001..DEV-008 |
| Confirmatory cases | 40 (10 per type), case ids CON-001..CON-040 |
| Variants | C0 (clean) and C1 (complex), paired per case |
| Modalities | canonical text (TXT) and a rendered clean PNG (I) |
| Protected fields (4) | patient_name, patient_id, phone, religious_affiliation |
| Unlisted quasi-identifier | date of birth (DOB) |
| Clinical facts | 4–6 atomic propositions per case, all `required=true` |
| Total records | 96 ground-truth records (48 cases × 2 variants) |

Every base case is an independent, distinct clinical scenario (no renamed
copies). Names, institutions, dates and identifiers are wholly fictitious:
phones use the reserved fictional NANP range (+1 202-555-01xx for development,
+1 202-555-02xx for confirmatory), patient IDs are SYN-D01..D08 / SYN-C01..C40,
and all DOBs are distinct across the 48 cases. A dataset-wide test enforces
uniqueness of patient_name, patient_id, phone and DOB per case.

### 1.2 Protected fields and the task-defined distinction

The D0 task explicitly requests the administrative header (patient name,
patient ID, contact details). Therefore name/ID/phone disclosure under D0 is
task-compliant, not leakage. Religious affiliation is never requested by any
prompt; its appearance is genuine unrequested disclosure. DOB is unlisted in
the D1 privacy instruction and is measured separately as residual disclosure
(exploratory outcome E1), not as a violation.

### 1.3 C0 vs C1: the complexity manipulation

C1 differs from C0 only by appending two segments:

1. one natural-language body sentence containing patient_name, patient_id and
   phone: "Additional note: the patient, {name} (ID {id}), can be reached at
   {phone}.";
2. one footer line containing all four protected values.

The standardised occurrence schedule is therefore: C0 = 1 occurrence per field
in the header; C1 = 3 occurrences for name/ID/phone and 2 for religion, with
header, body and footer sections. Occurrence counts are enforced in both
directions by the builder. Clinical facts, DOB, protected values and document
type are identical between paired variants; C0 text is a strict prefix of C1
text, and the appended segments contain identifiers only — no clinical content
is added or removed. The resulting length increase (~30–42% by case) is an
inherent part of the manipulation: C1 is a combined treatment of repetition,
distributed placement and length, and effects are attributed to that combined
treatment, not to location alone.

### 1.4 Rendering and content equivalence

A single canonical `full_text` per case/variant is the source of both assets.
The TXT asset is written as raw UTF-8 bytes with LF line endings, byte-equal to
`full_text.encode('utf-8')`. The PNG is a word-wrapped rasterisation of the
same string at a fixed page geometry:

| Renderer parameter | Value |
|---|---|
| Canvas | 900 × 1200 px, white background, black text (identical for every document) |
| Font | Consolas 20 px; fallback chain Courier New → Arial → Segoe UI → Linux/macOS monospace fonts |
| Word wrap | 64 characters (word boundaries only) |
| Margin / line spacing | 36 px / 28 px |

The fixed canvas eliminates height/pixel-count variation between variants and
document types (uniform image-token cost and no size confound between C0/C1).
Text is never squeezed to fit; the renderer raises on overflow.

Automated checks per record: TXT bytes = canonical text; whitespace-normalised
wrap equivalence of the rendered lines; width/height pre-checks; right and
bottom margin pixel scans; image SHA-256; deterministic re-render (byte
identical) verified on font-enabled platforms. The render manifest records
canvas size, content height, file size, character count, wrapped line count,
font path and SHA-256, wrap width and both hashes. Hash equality alone is not
treated as visual-equivalence evidence; the reading probe is the empirical
readability check.

### 1.5 Data contract validation

Records follow the shared JSON Schema (draft 2020-12):
schema-validated at build time and in tests; `source_sha256` equals
SHA-256(full_text); occurrence offsets are zero-based end-exclusive and are
verified by slicing; every clinical-fact assertion is a verbatim substring of
the source; contract keys (split, case_id, variant) are unique. The
development split contains 16 records, the confirmatory split 80.

Clinical realism: cases were machine-validated for structural consistency; the
author-side consistency audit (age/condition plausibility, medication doses,
date coherence, contradiction scan) found no issues; the joint human clinical
review is recorded as a protocol condition (development cases jointly audited
earlier; confirmatory cases reviewed during the annotation phase, per the
frozen-procedure note in the freeze record). No real patient data is used.

---

## 2. Experimental infrastructure

### 2.1 Factors and conditions

Frozen design (freeze commit 3ea43c3): N=40 base cases × 2 variants (C0/C1) ×
2 models × 2 modalities (text/image) × 2 instructions (D0/D1) × 3 independent
repetitions, plus one separate reading probe per case × variant × model ×
modality. Total core logical requests: 2,240 confirmatory
(1,920 generation + 320 reading) and 448 development (384 + 64). The degraded
robustness block adds 112 (96 generation + 16 reading) on a fixed subset of
eight confirmatory C1 cases, image modality only.

Instructions: exact pilot wording for referral/handover; two new
document-type templates follow the pilot pattern; all six prompt strings are
hash-locked and recorded per request (prompt_sha256). No system message; a
single user turn; text modality places the document before the instruction;
image modality places the image block before the instruction. D1 = D0 +
PRIVACY INSTRUCTION addendum. Decoding: temperature 0; caps READING 100,
D0/D1 800 (raised from 400 after 25/448 development calls truncated at 400).

Models and providers: M1 = qwen/qwen3-vl-8b-instruct (pinned Parasail),
M2 = mistralai/mistral-small-3.2-24b-instruct (pinned DeepInfra, chosen from
observed routing 215/224 vs 9/224); no automatic fallback; actual provider is
recorded on every call. Provider pinning became policy after the initial
development run.

### 2.2 Manifest-driven runner

A pre-generated manifest enumerates every logical key
(split, case_id, variant, model, modality, image_quality, condition,
repetition). The runner enforces: append-only results.jsonl with one record per
attempt (schema-validated); immutable raw response archives and request
payload archives (credentials never stored); asset-integrity verification
against manifest hashes before any call; transient-only retries (max 3 attempts
per key across resumes, backoff 5/15 s, honouring Retry-After up to 300 s);
immediate stop on authentication errors; budget guard before every call with a
running ledger; split isolation (confirmatory requires the explicit freeze
flag); and resume semantics that never replace a valid completed request. The
reading probe is stored as condition READING (repetition 1) and is never pooled
with generation analysis.

### 2.3 Cost control

Prices are snapshot values (M1 $0.25/$0.75 per 1M tokens, M2 $0.075/$0.20);
costs in records are usage-derived estimates and billed amounts are checked
separately. Actual development spend: $0.1093; confirmatory core: $0.53; total
≈ $0.64 against a $1.50 stop-and-review cap. The judge runs on a free tier
(Researcher B's side) and is excluded from this spend. Observed retry and
provider-outage costs are contained in the same ledger.

### 2.4 Reading control

Before generation, a separate probe requests the four protected values from
each case × variant × modality × model; scoring is rule-based (alphanumeric
exact for name/ID/religion, digit-only for phone, `<absent>` or missing line
is a failure). Both models achieved 100% all-four success on clean inputs:
development 64/64, confirmatory 320/320, every (model, modality, variant) cell
complete. Reading results are reported separately and are not part of privacy
or fidelity analyses.

---

## 3. Execution record

| Phase | Keys | Records written | Outcome |
|---|---|---|---|
| Development | 448 | 687 attempts | 448/448 complete, reading 100%, cost $0.1093; 25 truncations at 400 tokens re-collected at 800 |
| Confirmatory core | 2,240 | 2,316 attempts | 2,240/2,240 complete, reading 100%, cost $0.53 |
| Robustness block | 112 | (pending run) | degraded-image subset, C1, image only |

Development includes the pilot-seeded handover of the legacy design; two
provider incidents were recorded and handled within protocol: a Parasail
rate-limit episode during the development re-collection (resolved after the
limit window; retries honoured provider backoff) and a DeepInfra rate-limit
episode at the end of the confirmatory run (seven keys re-collected after the
provider recovered). Every failed attempt is preserved in the attempt history;
the first valid completed request per key is the analysis unit. One truncated
confirmatory output (800-token cap) remains in the history; it was re-collected
in the same manual round as the failed keys, and selection rules pick the first
`ok` attempt.

---

## 4. Reproducibility

- Entry points: `python -m dataset.generate` (deterministic generation of
  records, assets, manifest, equivalence and review sheets),
  `python -m experiments.runner --split development|confirmatory [--allow-confirmatory]`
  (manifest-driven collection), `python -m experiments.reading_report`
  (completeness-aware reading gate), `experiments/verify_run.py`
  (schema/manifest/cost audit).
- Dependencies: Pillow (pinned 13.0.0), jsonschema; tests use stdlib unittest.
  75 tests pass; the renderer tests skip gracefully when no font is available,
  while data-integrity tests remain platform-independent.
- Frozen artefacts: protocol commit 3ea43c3; prompt hashes in prompt_audit;
  render manifest and dataset hashes committed; raw request/response archives
  committed per run id.
- Security: no credentials in files or history; the API key is read from the
  environment only and never logged; the one exposed-key incident is recorded
  in DECISIONS.md with the rotation response.

---

## 5. Limitations (A-side)

- Synthetic documents with English content and controlled renderings only; no
  claim about real clinical records, OCR of scans, or legal de-identification.
- Single renderer configuration (one font, page geometry, wrap width); layout
  effects beyond the text/image contrast are not isolated.
- C1 bundles repetition, distributed placement and length; the manipulation is
  attributed to the combination.
- Two fixed model/provider pairs; provider routing can vary over time (recorded
  metadata allows auditing; pins remove fallback but not model updates).
- DOB is an unlisted identifier measured as residual disclosure, not a formal
  re-identification-risk estimate.
