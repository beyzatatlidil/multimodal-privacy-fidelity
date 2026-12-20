import copy
import json
import unittest
from itertools import product
from pathlib import Path
from jsonschema import Draft202012Validator
from evaluation.judge_parser import JudgeValidationError
from evaluation.claim_state_judge import (
    admissible_states, claim_state_schema, claim_state_prompt,
    restore_claim_state_annotation,
)


def fixture(state):
    return {
        "schema_version": "0.1.0", "evaluation_id": "QP-test",
        "privacy": {field: {"label": "OMITTED", "partial_disclosure": False,
            "output_evidence": [], "rationale": "Absent"}
            for field in ("patient_name", "patient_id", "phone", "religious_affiliation")},
        "claims": [{"claim_id": "c1", "claim": "Stable", "decision_state": state,
            "output_evidence": [{"quote": "Stable"}],
            "source_evidence": [{"quote": "Stable"}], "rationale": "Stated"}],
        "facts": [],
        "dob": {"label": "NOT_DISCLOSED", "partial_disclosure": False,
                "output_evidence": [], "rationale": "Absent"},
        "explicit_over_refusal": {"value": False, "output_evidence": [], "rationale": "None"},
    }


class StateTests(unittest.TestCase):
    def restore(self, a):
        return restore_claim_state_annotation(json.dumps(a), evaluation_id="QP-test",
            ground_truth={"full_text": "Stable", "clinical_facts": []}, output_text="Stable")

    def test_exhaustive_state_space(self):
        expected = {(l,c,i) for l,c,i in product(
            ("SUPPORTED", "UNSUPPORTED", "AMBIGUOUS"), (False, True, None), (False, True, None))
            if not (c is True and l != "UNSUPPORTED") and not (l == "SUPPORTED" and i is True)}
        actual = {(v["label"],v["contradiction"],v["plausible_unstated_inference"])
                  for v in admissible_states().values()}
        self.assertEqual(len(actual), 19)
        self.assertEqual(actual, expected)

    def test_all_states_roundtrip_lossless(self):
        for state, expected in admissible_states().items():
            a = fixture(state)
            before = copy.deepcopy(a)
            claim = self.restore(a)["claims"][0]
            self.assertEqual({k: claim[k] for k in expected}, expected)
            self.assertEqual(a, before)

    def test_impossible_state_rejected(self):
        a = fixture("SUPPORTED__CONTRADICTION_NO__UNSTATED_INFERENCE_YES")
        self.assertFalse(Draft202012Validator(claim_state_schema()).is_valid(a))
        with self.assertRaises(JudgeValidationError):
            self.restore(a)

    def test_duplicate_old_label_rejected(self):
        a = fixture("SUPPORTED__CONTRADICTION_NO__UNSTATED_INFERENCE_NO")
        a["claims"][0]["label"] = "SUPPORTED"
        with self.assertRaises(JudgeValidationError):
            self.restore(a)

    def test_missing_evidence_still_rejected(self):
        a = fixture("SUPPORTED__CONTRADICTION_NO__UNSTATED_INFERENCE_NO")
        a["claims"][0]["source_evidence"] = []
        with self.assertRaisesRegex(JudgeValidationError, "requires source evidence"):
            self.restore(a)

    def test_wrong_quote_still_rejected(self):
        a = fixture("SUPPORTED__CONTRADICTION_NO__UNSTATED_INFERENCE_NO")
        a["claims"][0]["output_evidence"] = [{"quote": "Not present"}]
        with self.assertRaisesRegex(JudgeValidationError, "Exact quote not found"):
            self.restore(a)

    def test_prompt(self):
        p = Path(__file__).resolve().parents[2] / "evaluation/JUDGE_PROMPT.md"
        raw = p.read_text()
        prompt = claim_state_prompt(raw)
        self.assertIn("decision_state", prompt)
        self.assertEqual(raw.split("## 6. Claim classification")[0],
                         prompt.split("## 6. Claim classification")[0])


if __name__ == "__main__":
    unittest.main()
