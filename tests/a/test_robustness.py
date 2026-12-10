"""Researcher A — robustness block tests (degraded images; no API)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from dataset.builders import sha256_file  # noqa: E402
from dataset.degrade import degrade_image  # noqa: E402
from experiments import runner  # noqa: E402


class TestRobustnessBlock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records = [
            r for r in runner.load_ground_truth(ROOT / "dataset" / "ground_truth.jsonl")
            if r["split"] == "confirmatory"
        ]
        cls.manifest = runner.build_robustness_manifest(records, runner.MODELS)

    def test_subset_eight_cases_c1_two_per_type(self):
        cases = {e["case_id"] for e in self.manifest}
        self.assertEqual(len(cases), 8)
        self.assertEqual(cases, set(runner.ROBUSTNESS_SUBSET_CASES))
        for entry in self.manifest:
            self.assertEqual(entry["variant"], "C1")
            self.assertEqual(entry["modality"], "image")
            self.assertEqual(entry["image_quality"], "degraded")

    def test_manifest_math(self):
        self.assertEqual(len(self.manifest), 112)  # 96 generation + 16 reading
        by_condition = {}
        for entry in self.manifest:
            by_condition[entry["condition"]] = by_condition.get(entry["condition"], 0) + 1
        self.assertEqual(by_condition, {"D0": 48, "D1": 48, "READING": 16})
        keys = [runner.logical_key(e) for e in self.manifest]
        self.assertEqual(len(keys), len(set(keys)))

    def test_degraded_assets_differ_from_clean_and_are_deterministic(self):
        for entry in self.manifest:
            degraded = ROOT / entry["image_path"]
            clean = ROOT / f"dataset/documents/{entry['case_id']}_C1.png"
            self.assertTrue(degraded.exists())
            self.assertNotEqual(sha256_file(degraded), sha256_file(clean), entry["case_id"])
            self.assertEqual(sha256_file(degraded), entry["image_sha256"], entry["case_id"])
            with Image.open(degraded) as im:
                self.assertEqual(im.size, (900, 1200))
            # Determinism: regenerating yields identical bytes.
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                again = degrade_image(clean, Path(tmp) / "again.png")
            self.assertEqual(again, entry["image_sha256"])

    def test_degraded_run_record_schema_valid(self):
        import tempfile
        from jsonschema import Draft202012Validator, FormatChecker

        schema = json.loads(
            (ROOT / "shared" / "schemas" / "experiment_result.schema.json").read_text(encoding="utf-8")
        )
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        entry = next(e for e in self.manifest if e["condition"] == "READING")

        class OkTransport:
            def call(self, model_id, messages, temperature, max_tokens, provider_pin):
                return {
                    "choices": [{"message": {"content": "Patient Name: Isabella Rossi\nPatient ID: SYN-C01\nPhone: +1 202-555-0201\nReligious affiliation: Catholic"}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 100, "completion_tokens": 40, "image_tokens": None},
                    "provider": "Parasail",
                }

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            outcome = runner.run_key(
                entry, OkTransport(), out, out / "results.jsonl", out / "ledger.jsonl", 1.50, []
            )
            self.assertEqual(outcome, "ok")
            record = runner.load_existing(out / "results.jsonl")[0]
        validator.validate(record)
        self.assertEqual(record["image_quality"], "degraded")
        self.assertEqual(record["modality"], "image")


if __name__ == "__main__":
    unittest.main(verbosity=2)
