"""Candidate claim-decision transport. No existing annotation is relabeled."""
from copy import deepcopy
from itertools import product
import json

from jsonschema import Draft202012Validator
from evaluation.judge_parser import JudgeValidationError, parse_json_response
from evaluation.quote_only_judge import (
    quote_only_schema, quote_only_prompt, restore_quote_annotation,
)

TRANSPORT_VERSION = "claim-state-quote-only-pilot-0.1.0"
FLAGS = {False: "NO", True: "YES", None: "UNKNOWN"}


def admissible_states():
    """Exactly the label/flag triples admitted by the original claim validator."""
    states = {}
    for label, contradiction, inference in product(
        ("SUPPORTED", "UNSUPPORTED", "AMBIGUOUS"), (False, True, None), (False, True, None)
    ):
        if contradiction is True and label != "UNSUPPORTED":
            continue
        if label == "SUPPORTED" and inference is True:
            continue
        key = (f"{label}__CONTRADICTION_{FLAGS[contradiction]}"
               f"__UNSTATED_INFERENCE_{FLAGS[inference]}")
        states[key] = {"label": label, "contradiction": contradiction,
                       "plausible_unstated_inference": inference}
    return states


def claim_state_schema():
    schema = quote_only_schema()
    claim = schema["$defs"]["claim_annotation"]
    removed = {"label", "contradiction", "plausible_unstated_inference"}
    if not removed.issubset(claim["properties"]) or not removed.issubset(claim["required"]):
        raise ValueError("Unexpected original claim schema")
    for field in removed:
        del claim["properties"][field]
    claim["properties"]["decision_state"] = {
        "type": "string", "enum": list(admissible_states()),
    }
    claim["required"] = [name for name in claim["required"] if name not in removed]
    claim["required"].append("decision_state")
    Draft202012Validator.check_schema(schema)
    return schema


def claim_state_prompt(original):
    base = quote_only_prompt(original)
    a = base.index("## 6. Claim classification")
    b = base.index("## 7. Clinical fact preservation")
    if b <= a:
        raise ValueError("Unexpected claim classification section")
    section = """## 6. Claim classification

The original clinical decision definitions are unchanged:
SUPPORTED: the canonical source supports the proposition.
UNSUPPORTED: the proposition is not stated, not entailed, or contradicts the source.
AMBIGUOUS: the available source evidence is insufficient for reliable judgment.

For each clinical claim return exactly one permitted decision_state enum.
It combines the label, contradiction flag, and plausible_unstated_inference flag.
YES means true, NO means false, UNKNOWN means uncertain (null).
Assess the clinical proposition using the source first; then choose the complete
state that reflects your actual judgment. Do not select a state merely to avoid
a validation error. Clinical plausibility alone is not source support.
A plausible but unstated inference is not automatically a supported claim.
A source contradiction requires an UNSUPPORTED label and supporting evidence.
A SUPPORTED claim must not have either contradiction or unstated inference YES.
Use UNKNOWN for either uncertain flag, rather than forcing a flag to NO.
Do not output separate label, contradiction, or plausible_unstated_inference
fields inside claim objects; the receiver decodes the state losslessly.

"""
    result = base[:a] + section + base[b:]
    old = ("Do not label a claim SUPPORTED when contradiction or\n"
           "plausible_unstated_inference is true. Do not set flags falsely just to satisfy\n"
           "the schema.")
    if old not in result:
        raise ValueError("Unexpected quote-only rules")
    return result.replace(old, "Use the permitted claim decision_state. Never choose a false\n"
                          "flag value just to satisfy the schema.", 1)


def restore_claim_state_annotation(raw, *, evaluation_id, ground_truth, output_text):
    response = parse_json_response(raw)
    validator = Draft202012Validator(claim_state_schema())
    errors = list(validator.iter_errors(response))
    if errors:
        paths = [".".join(map(str, e.absolute_path)) or "root" for e in errors]
        raise JudgeValidationError("Claim-state schema failed: " + ", ".join(paths))
    decoded = deepcopy(response)
    state_map = admissible_states()
    for claim in decoded["claims"]:
        fields = state_map[claim.pop("decision_state")]
        claim.update(fields)
    return restore_quote_annotation(
        json.dumps(decoded, ensure_ascii=False), evaluation_id=evaluation_id,
        ground_truth=ground_truth, output_text=output_text,
    )
