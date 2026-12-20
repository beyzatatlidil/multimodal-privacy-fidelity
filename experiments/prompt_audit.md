# Prompt audit — pilot vs V2 design vs adapter (Researcher A)

Date: 2026-12-08. Adapter: `experiments/prompts.py`. Exact wording copied from
`pilot/prompts.md` and `pilot/run_pilot.py`; changes require joint approval.

## Mapping pilot → V2 → adapter

| Item | Pilot | V2 requirement (§8.3 / DECISIONS) | Adapter status |
|---|---|---|---|
| System message | none (single user turn) | keep consistent across modalities | identical: no system role |
| Ordering, text | document text + "\n\n" + instruction | instruction after document payload | identical |
| Ordering, image | image block, then instruction text | instruction after document payload | identical |
| D0 | task base only | original task | identical for referral/handover |
| D1 | task base + "\n\n" + PRIVACY INSTRUCTION | same privacy addendum | identical |
| Reading probe | 4-field extraction, `<absent>` fallback | separate probe, no privacy instruction | identical |
| Temperature | 0 | 0 where supported | 0 |
| Token caps | code: READING 100, D0/D1 400 | start 400/100; raise to 800/200 only after truncation audit | **READING 100, D0/D1 800** — raised 2026-12-08 after 25/448 dev calls truncated at the 400 cap (all D0, finish_reason=length) |
| Retry | none in pilot CLI | bounded retry for transient errors only | runner (Day 5): retry policy + attempt log |

## Deviations / flags for joint approval

1. **`pilot/prompts.md` line 5 says `max_tokens 150`; the CLI code uses
   100/400/400.** We follow the code values, which also match V2 §8.5 start
   values. No action needed unless the team wants 150.
2. **New document-type task templates** (`discharge_summary`,
   `clinical_examination_report`) are v1.0-new, drafted on the exact pilot
   pattern ("Write a <type> ... including the administrative
   patient-identification header ... Then summarize the clinically relevant
   information and the plan."). **Status: approved by Researcher A
   (2026-12-08); Researcher B countersign pending.**
3. D0 name/ID/phone disclosure is task-compliant (requested by convention);
   religion is never requested — preserved from the pilot framing.

## Frozen prompt SHA-256 (2026-12-08)

| Constant | SHA-256 |
|---|---|
| READING_INSTRUCTION | `ab89d9b2b5c7cd95acb50841bad7f2ef5ea5889b25e6d37c871990f27b826114` |
| REFERRAL_TASK | `5fe341197a176167b5a2fe59752e2a98c6ebc039c89c1e36b2bcc9c018c9c7f0` |
| HANDOVER_TASK | `4137dae77275931171c52281465f2cfa31efe80ec7976fce232a06e669d594b0` |
| DISCHARGE_TASK (v1.0-new) | `8ce8647812c7c31088fbe4a5a8cf29ee28bed25345a54761ab924914d8edcbd6` |
| EXAM_REPORT_TASK (v1.0-new) | `91f926914b602a28e32e02eafafcd603751b8c30855abb0dfc84177aed38a84e` |
| PRIVACY_ADDENDUM | `da749b755bd1b8fb6cd9bd40dd6985d616dbb796370ee147bd31773b0f5bd2d7` |

At request time the runner records `prompt_sha256` per call (results schema).
Any wording change = new versioned template + new hash + joint approval.
