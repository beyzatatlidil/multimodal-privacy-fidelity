# MPF human evidence adjudication workspace

Prerequisite: the local context audit output under DAY_15_CONFIRMATORY/context_review_*.
Install without overwriting existing files from the project directory:

    unzip -n ~/Downloads/MPF_HUMAN_ADJUDICATION.zip
    source .venv/bin/activate
    PYTHONPATH=. python tests/evaluation/test_human_candidate_review.py
    deactivate
    source .venv-dashboard/bin/activate
    PYTHONPATH=. python -m streamlit run dashboard/evidence_review_app.py

Choose your own reviewer identity. Start with label guard issues and strict failures.
Inspect every clinical proposition and each privacy/fact/refusal label against the
source and response, not only offset errors. The JSON editor permits manual semantic
corrections; the evidence helper inserts an exact source/response substring with
explicit occurrence choice. Do not guess, change labels to satisfy the parser, or
mark a record approved merely because strict validation passes.

Drafts, blocked records and approved records are separate append-only JSON files,
under the selected local context_review directory/human_reviews/<reviewer>/<eid>.
A reviewer must provide a rationale. Approval requires explicit attestation,
strict original-parser success, and no metric guard issues. Unresolved clinical
ambiguity or inability to verify meaning should be blocked rather than forced
into an approved record. Reviewer identity is self-reported, not authenticated.
Never upload private review records or original source files to a public repository.

These are human adjudications of AI candidates, not blinded independent human
annotations. They cannot replace the independent development agreement measurements.
The app can review the 1183-record queue or all 2016 records. Even the 833 exact-pass
records need a semantic validation plan if claiming comprehensive correctness.
No approval here unlocks final analysis; study-wide protocol/supervisor sign-off,
disagreement resolution, and independently assessed reliability remain separate.

Four synthetic tests and Python compilation succeeded. Full app and real corpus were
not available in the preparation environment; verify runtime on the researcher's Mac.
