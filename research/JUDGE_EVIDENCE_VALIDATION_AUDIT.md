# Judge Evidence Validation Audit

Date: 2026-12-19
Status: Pending joint protocol decision

## Completed execution

- Confirmatory judge responses: 2016/2016.
- Core: 1920; robustness: 96.
- Schema and manifest verification: PASS.
- Model: google/gemini-3.5-flash-lite.
- Provider: Google AI Studio via OpenRouter Standard sync.
- Total billed cost including smoke tests: USD 16.80478212.

## Strict validation

- Original development strict validation: 0/36.
- Original confirmatory strict validation: 0/2016.
- Failures predominantly concern evidence offsets.
- Additional failures concern absent or ambiguous evidence
  and inconsistent annotation labels.

## Exact evidence anchoring simulation

Only uniquely occurring verbatim quotations were assigned
recomputed Unicode character offsets.

- Development: 15/36 passed strict validation after simulation.
- Confirmatory: 833/2016 passed strict validation after simulation.
- Original records modified: 0.
- Additional API calls: 0.
- Semantic labels unchanged.

No result has been promoted to final-analysis eligibility.

## Required joint decisions

1. Approve or reject deterministic exact evidence re-anchoring.
2. Define handling of missing and ambiguous evidence.
3. Define adjudication of inconsistent semantic labels.
4. Evaluate human-human and human-judge agreement on the
   eligible independent development annotations.
5. Freeze missingness, adjudication and primary analysis rules.
6. Resolve any further API requirements and budget jointly.

Invalid records must not be silently discarded, relabeled,
or accepted by weakening validation without a documented
protocol amendment.

## Reading assessment

- Development: 64/64 complete and correct.
- All eight development cells passed the reading threshold.
- Confirmatory inventory: 336/336 completed probes.
- Clean image: 160; text: 160; degraded image: 16.
- Confirmatory reading scoring awaits protocol approval.

Final confirmatory analysis remains locked.
