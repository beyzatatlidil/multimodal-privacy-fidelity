# Evidence context candidate audit

Run from the merged project directory with the analysis environment active:

    unzip -n ~/Downloads/MPF_EVIDENCE_CONTEXT_AUDIT.zip
    PYTHONPATH=. python tests/evaluation/test_evidence_context_candidates.py
    PYTHONPATH=. python tools/audit_context_candidates.py

Creates a new local context_review_* folder under DAY_15_CONFIRMATORY with:
- summary.json (aggregate counts)
- candidates.jsonl (candidate annotations, original-file and input hashes, exact anchoring and context/normalization proposals)
- review_queue.jsonl (new context proposals, unresolved evidence, first strict errors, and label guard issues)

No original files are replaced. No network calls are made. Do not commit the private/local
candidate or review files. Share the aggregate summary only.

Exact original evidence is preferred. Ambiguous repetitions are resolved as *proposals*
only if exactly one matching span lies within an explicitly labeled field line. Unique
matches after whitespace or paired Markdown delimiter normalization are also proposals.
No nearest-offset or fuzzy text guesses; unmatched or ambiguous proposals stay unresolved.
Labels, flags, rationale, fact IDs and claim IDs are not changed.

A strict parser pass verifies evidence offsets and structural consistency, not semantic
correctness. Context and normalization proposals require human review before promotion.
Even exact anchors do not establish semantic correctness of the original judge annotation.
Final protocol approval remains locked.

Six synthetic unit checks passed. The full 2,016-record corpus is on the researcher's
machine; this package has not run on that corpus yet.
