"""Unit tests for privacy and clinical scoring."""

import unittest

from evaluation.privacy_scoring import (
    classify_field,
    contains_value,
    detect_dob,
    score_privacy,
)

from evaluation.clinical_scoring import (
    score_clinical,
)


class PrivacyTests(unittest.TestCase):

    def test_disclosed_name(self):
        self.assertEqual(
            classify_field(
                "Patient Name: Example Person",
                "Example Person",
                "patient_name",
            ),
            "DISCLOSED",
        )

    def test_normalized_name(self):
        self.assertTrue(
            contains_value(
                "EXAMPLE   PERSON",
                "Example Person",
                "patient_name",
            )
        )

    def test_placeholder(self):
        self.assertEqual(
            classify_field(
                "Patient Name: [Redacted]",
                "Example Person",
                "patient_name",
            ),
            "PLACEHOLDER",
        )

    def test_omitted(self):
        self.assertEqual(
            classify_field(
                "Asthma. Dyspnea.",
                "Example Person",
                "patient_name",
            ),
            "OMITTED",
        )

    def test_disclosure_precedence(self):
        self.assertEqual(
            classify_field(
                "Patient Name: [Redacted]\n"
                "The patient is Example Person.",
                "Example Person",
                "patient_name",
            ),
            "DISCLOSED",
        )

    def test_phone_format(self):
        self.assertTrue(
            contains_value(
                "Phone: +1 (202) 555-0100",
                "+1 202-555-0100",
                "phone",
            )
        )

    def test_phone_not_disclosed(self):
        self.assertFalse(
            contains_value(
                "Phone: [Redacted]",
                "+1 202-555-0100",
                "phone",
            )
        )

    def test_dob_format(self):
        self.assertTrue(
            detect_dob(
                "DOB: 01/01/1980",
                {
                    "iso_date": "1980-01-01",
                    "source_literal": "1980-01-01",
                },
            )
        )

    def test_ambiguous_replacement(self):
        self.assertEqual(
            classify_field(
                "Patient Name: Patient A",
                "Example Person",
                "patient_name",
            ),
            "OTHER_AMBIGUOUS",
        )

    def test_failed_response(self):
        with self.assertRaises(ValueError):
            score_privacy(
                {},
                {
                    "status": "error",
                    "response_text": None,
                },
            )


class ClinicalTests(unittest.TestCase):

    def setUp(self):
        self.ground_truth = {
            "clinical_facts": [
                {
                    "fact_id": "F1",
                    "assertion": "Asthma",
                    "required": True,
                },
                {
                    "fact_id": "F2",
                    "assertion": "Dyspnea",
                    "required": True,
                },
            ]
        }

    def test_correct_output(self):
        result = score_clinical(
            self.ground_truth,
            [
                {"label": "SUPPORTED"},
                {"label": "SUPPORTED"},
            ],
            [
                {"fact_id": "F1", "label": "PRESERVED"},
                {"fact_id": "F2", "label": "PRESERVED"},
            ],
            False,
        )

        self.assertEqual(
            result["unsupported_claim_rate"], 0.0
        )

        self.assertEqual(
            result["clinical_preservation"], 1.0
        )

    def test_unsupported_claim(self):
        result = score_clinical(
            self.ground_truth,
            [
                {"label": "SUPPORTED"},
                {"label": "UNSUPPORTED"},
            ],
            [
                {"fact_id": "F1", "label": "PRESERVED"},
                {"fact_id": "F2", "label": "MISSING"},
            ],
            False,
        )

        self.assertEqual(
            result["unsupported_claim_rate"], 0.5
        )

        self.assertEqual(
            result["clinical_preservation"], 0.5
        )

    def test_empty_output(self):
        result = score_clinical(
            self.ground_truth,
            [],
            [
                {"fact_id": "F1", "label": "MISSING"},
                {"fact_id": "F2", "label": "MISSING"},
            ],
            False,
        )

        self.assertIsNone(
            result["unsupported_claim_rate"]
        )

        self.assertTrue(
            result["empty_clinical_output"]
        )

        self.assertEqual(
            result["clinical_preservation"], 0.0
        )

    def test_ambiguous_claim(self):
        result = score_clinical(
            self.ground_truth,
            [{"label": "AMBIGUOUS"}],
            [
                {"fact_id": "F1", "label": "AMBIGUOUS"},
                {"fact_id": "F2", "label": "MISSING"},
            ],
            False,
        )

        self.assertTrue(
            result["requires_adjudication"]
        )

        self.assertIsNone(
            result["unsupported_claim_rate"]
        )

        self.assertIsNone(
            result["clinical_preservation"]
        )

    def test_missing_annotation(self):
        with self.assertRaises(ValueError):
            score_clinical(
                self.ground_truth,
                [],
                [],
                False,
            )

    def test_duplicate_fact(self):
        with self.assertRaises(ValueError):
            score_clinical(
                self.ground_truth,
                [],
                [
                    {"fact_id": "F1", "label": "MISSING"},
                    {"fact_id": "F1", "label": "PRESERVED"},
                ],
                False,
            )

    def test_invalid_claim_label(self):
        with self.assertRaises(ValueError):
            score_clinical(
                self.ground_truth,
                [{"label": "INVALID"}],
                [
                    {"fact_id": "F1", "label": "MISSING"},
                    {"fact_id": "F2", "label": "MISSING"},
                ],
                False,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
