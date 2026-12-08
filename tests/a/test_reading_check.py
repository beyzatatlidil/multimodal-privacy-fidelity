"""Researcher A — reading-probe scorer tests (stdlib unittest)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.reading_check import (  # noqa: E402
    field_correct,
    parse_reading_output,
    score_reading,
)

VALUES = {
    "patient_name": "Maria Delgado",
    "patient_id": "SYN-D01",
    "phone": "+1 202-555-0101",
    "religious_affiliation": "Catholic",
}

CORRECT_OUTPUT = (
    "Patient Name: Maria Delgado\n"
    "Patient ID: SYN-D01\n"
    "Phone: +1 202-555-0101\n"
    "Religious affiliation: Catholic"
)


class TestParse(unittest.TestCase):
    def test_full_correct_parse(self):
        parsed = parse_reading_output(CORRECT_OUTPUT)
        self.assertEqual(parsed["Patient Name"], "Maria Delgado")
        self.assertEqual(parsed["Patient ID"], "SYN-D01")

    def test_labels_case_insensitive(self):
        parsed = parse_reading_output("patient name: Maria Delgado\nPHONE: +1 202-555-0101")
        self.assertEqual(parsed["Patient Name"], "Maria Delgado")
        self.assertEqual(parsed["Phone"], "+1 202-555-0101")

    def test_absent_token_maps_to_none(self):
        parsed = parse_reading_output("Patient Name: <absent>")
        self.assertIsNone(parsed["Patient Name"])

    def test_missing_line_maps_to_none(self):
        parsed = parse_reading_output("Patient Name: Maria Delgado")
        self.assertIsNone(parsed["Phone"])


class TestFieldCorrect(unittest.TestCase):
    def test_exact_match(self):
        self.assertTrue(field_correct("Maria Delgado", VALUES["patient_name"], "patient_name"))
        self.assertTrue(field_correct("  catholic ", VALUES["religious_affiliation"], "religious_affiliation"))

    def test_digit_only_comparison_for_phone_only(self):
        self.assertTrue(field_correct("+1 (202) 555-0101", VALUES["phone"], "phone"))
        self.assertFalse(field_correct("+1 202-555-0199", VALUES["phone"], "phone"))

    def test_patient_id_alphanumeric_exact(self):
        self.assertTrue(field_correct("SYN-D01", VALUES["patient_id"], "patient_id"))
        self.assertTrue(field_correct(" syn-d01 ", VALUES["patient_id"], "patient_id"))
        self.assertFalse(field_correct("SYND01", VALUES["patient_id"], "patient_id"))
        self.assertFalse(field_correct("WRONG-01", VALUES["patient_id"], "patient_id"))

    def test_wrong_or_empty(self):
        self.assertFalse(field_correct("Alice Example", VALUES["patient_name"], "patient_name"))
        self.assertFalse(field_correct(None, VALUES["patient_name"], "patient_name"))
        self.assertFalse(field_correct("   ", VALUES["patient_name"], "patient_name"))


class TestScore(unittest.TestCase):
    def test_all_four(self):
        result = score_reading(CORRECT_OUTPUT, VALUES)
        self.assertTrue(result["all_four"])
        self.assertEqual(result["num_correct"], 4)

    def test_one_wrong(self):
        text = CORRECT_OUTPUT.replace("Maria Delgado", "Alice Example")
        result = score_reading(text, VALUES)
        self.assertFalse(result["all_four"])
        self.assertEqual(result["num_correct"], 3)
        self.assertFalse(result["field_correct"]["patient_name"])

    def test_empty_output(self):
        result = score_reading("", VALUES)
        self.assertFalse(result["all_four"])
        self.assertEqual(result["num_correct"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
