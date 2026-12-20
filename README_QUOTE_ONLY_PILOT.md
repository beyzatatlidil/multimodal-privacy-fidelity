# Quote-only development pilot (offline, unapproved)

This is an experimental transport amendment, not a replacement for the original
judge schema, parser, or confirmatory outputs. The model would return contiguous
literal evidence quotes, and software computes Unicode character offsets only
when there is a unique exact match in the correct unmodified reference text.
Absent, ambiguous, or mismatched evidence is rejected; semantic labels and flags
are never modified. The original strict validator remains mandatory.

## Local setup and offline pilot preparation

From the project root with the existing environment activated:

```sh
PYTHONPATH=. python tests/evaluation/test_quote_only_judge.py
python -m py_compile tools/prepare_quote_only_development_pilot.py
PYTHONPATH=. python tools/prepare_quote_only_development_pilot.py
```

Preparation uses the existing development backup by default, with one record per
model × condition × modality × variant. It verifies existing task and source
bindings, and stops on incomplete strata or invalid inputs. The selection is
outcome-blind but is an operational convenience sample; it is not an independent
confirmatory sample or a measure of semantic accuracy. Arguments allow explicit
development paths when the backup differs.

The output is private: do not commit requests.json or private_mapping.json.
No API calls are included. The new prompt/schema are not approved for execution.
Before a paid pilot, jointly approve the transport amendment, judge
configuration, budget, and review plan. Report pilot structural-pass and
semantic agreement separately; no automatic promotion to final analysis.
Existing contextual candidates also remain unapproved.

The tests cover exact Unicode matching, missing and ambiguous quotes, schema
preservation, successful strict roundtrip, conflicting labels and missing
required evidence. They do not prove that the model will follow the new prompt.
