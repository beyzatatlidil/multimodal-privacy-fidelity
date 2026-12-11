# Day 13 — Batch Evaluation and Preliminary Analysis

## Completed
- Prepared 36 offline Gemini evaluation requests.
- Verified request integrity using SHA-256.
- Implemented a controlled batch evaluation runner.
- Generated three preliminary development figures.
- No live API calls were made.

## Preliminary Results
- AI-annotated clinical information preservation: 100%
  among records with resolved required-fact labels.
- Unsupported claim rates were highest in handover documents.
- Privacy annotations: 144 fields.
  - Disclosed: 77
  - Omitted: 50
  - Placeholder: 17

## Limitations
- Annotations were AI-generated, not independent human judgments.
- Semantic validation and adjudication remain pending.
- Pooled disclosure counts are not privacy violation rates.
- D0 and D1 conditions require separate analysis.
- Results are not eligible for confirmatory inference.

## Pending
- Independent human validation.
- Protocol approval and live Judge evaluation.
- Confirmatory experiment results.
- Final statistical analysis and reporting.
