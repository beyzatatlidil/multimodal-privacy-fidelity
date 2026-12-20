import copy
import json
import unittest
from tools.prepare_quote_only_development_pilot import select_pilot
from pathlib import Path
from evaluation.judge_parser import JudgeValidationError, load_schema
from evaluation.quote_only_judge import (
    locate_quote, quote_only_schema, quote_only_prompt, restore_quote_annotation,
)


def annotation():
    return {
        "schema_version": "0.1.0", "evaluation_id": "QP-test",
        "privacy": {field: {"label": "OMITTED", "partial_disclosure": False,
            "output_evidence": [], "rationale": "Absent"}
            for field in ("patient_name", "patient_id", "phone", "religious_affiliation")},
        "claims": [{"claim_id": "c1", "claim": "Stable", "label": "SUPPORTED",
            "contradiction": False, "plausible_unstated_inference": False,
            "output_evidence": [{"quote": "Stable"}],
            "source_evidence": [{"quote": "Stable"}], "rationale": "Stated"}],
        "facts": [],
        "dob": {"label": "NOT_DISCLOSED", "partial_disclosure": False,
                "output_evidence": [], "rationale": "Absent"},
        "explicit_over_refusal": {"value": False, "output_evidence": [], "rationale": "None"},
    }


class QuoteOnlyTests(unittest.TestCase):
    def restore(self, a, source="é Stable", output="Stable"):
        return restore_quote_annotation(json.dumps(a), evaluation_id="QP-test",
          ground_truth={"full_text": source, "clinical_facts": []}, output_text=output)

    def test_schema_copy(self):
        original = load_schema()
        copy_before = copy.deepcopy(original)
        schema = quote_only_schema(original)
        self.assertEqual(schema["$defs"]["evidence"]["required"], ["quote"])
        self.assertEqual(original, copy_before)

    def test_unicode(self):
        self.assertEqual(locate_quote("Stable", "é🙂 Stable")["start"], 3)

    def test_repeat_and_overlap(self):
        for quote, text in [("x", "x x"), ("aa", "aaa")]:
            with self.assertRaises(JudgeValidationError):
                locate_quote(quote, text)

    def test_not_found(self):
        with self.assertRaises(JudgeValidationError):
            locate_quote("Stable", "stable")

    def test_empty(self):
        with self.assertRaises(JudgeValidationError):
            locate_quote(" ", "a b")

    def test_strict_roundtrip(self):
        a = annotation()
        before = copy.deepcopy(a)
        result = self.restore(a)
        self.assertEqual(a, before)
        self.assertEqual(result["claims"][0]["source_evidence"][0]["start"], 2)
        self.assertEqual(result["claims"][0]["label"], "SUPPORTED")

    def test_conflict_still_fails(self):
        a = annotation()
        a["claims"][0]["plausible_unstated_inference"] = True
        with self.assertRaisesRegex(JudgeValidationError, "unstated inference"):
            self.restore(a)

    def test_missing_source_still_fails(self):
        a = annotation()
        a["claims"][0]["source_evidence"] = []
        with self.assertRaisesRegex(JudgeValidationError, "requires source evidence"):
            self.restore(a)

    def test_offsets_rejected_in_transport(self):
        a = annotation()
        a["claims"][0]["source_evidence"][0]["start"] = 2
        with self.assertRaisesRegex(JudgeValidationError, "Quote-only schema failed"):
            self.restore(a)

    def test_prompt_only_changes_evidence_section(self):
        path = Path(__file__).resolve().parents[2] / "evaluation/JUDGE_PROMPT.md"
        raw = path.read_text()
        new = quote_only_prompt(raw)
        self.assertEqual(raw.split("## 10. Evidence requirements")[0],
                         new.split("## 10. Evidence requirements")[0])
        self.assertEqual(raw.split("## 11. Output requirements")[1],
                         new.split("## 11. Output requirements")[1])


    def test_balanced_pilot_selection(self):
        rows = [{"experiment_result": {
            "run_id": f"{m}-{c}-{d}-{v}-{i}", "split": "development",
            "status": "ok", "model_id": m, "condition": c, "modality": d,
            "variant": v, "image_quality": "clean" if d == "image" else "not_applicable",
        }} for m in ("A", "B") for c in ("D0", "D1") for d in ("text", "image")
            for v in ("C0", "C1") for i in range(2)]
        picked = select_pilot(rows)
        self.assertEqual(len(picked), 16)
        self.assertEqual(picked, select_pilot(list(reversed(rows))))
        with self.assertRaisesRegex(ValueError, "Expected 16"):
            select_pilot(rows[:-2])

    def test_confirmatory_excluded(self):
        row = {"experiment_result": {"split": "confirmatory", "status": "ok"}}
        with self.assertRaisesRegex(ValueError, "Expected 16"):
            select_pilot([row])


if __name__ == "__main__":
    unittest.main()
