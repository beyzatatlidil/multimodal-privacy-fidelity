# Experimental claim-state transport (offline only)

The earlier quote-only development pilot had 11/16 strict passes. Four failures
involved SUPPORTED combined with plausible_unstated_inference=true; the other
record had missing literal evidence matches. Context normalization recovered
none of the five failed records.

The candidate transport replaces the three independent claim label/flag
outputs with one 19-value decision_state enum. Every state decodes losslessly to
one allowed original label/flag triple, including unknown flags. It removes no
original semantic categories; it does not silently repair prior labels. The
unchanged original strict validator still enforces all evidence and other
rules, including required source evidence and exact quote positions.

The new pilot preparation reuses the same 16 development inputs for a paired
operational comparison. This is an adaptive development experiment (not an
independent holdout test). The new method can prevent forbidden combinations
in schema-valid responses, but cannot establish semantic label correctness.
Existing human agreement and unresolved confirmatory labels are not changed.

## Local preparation, no API calls

```sh
PYTHONPATH=. python tests/evaluation/test_claim_state_judge.py
PYTHONPATH=. python tools/prepare_claim_state_pilot.py --previous-pilot "$HOME/Projects/Backups/Thesis_Daily_Reports/READING_VALIDATION/quote_only_pilot_20261220_222738"
```

The private output folder contains the paired requests, mapping and summary.
Never commit the request or mapping files. No API execution is included or
authorized. If a separately approved pilot performs better structurally,
independent semantic review remains necessary before broader adoption.
