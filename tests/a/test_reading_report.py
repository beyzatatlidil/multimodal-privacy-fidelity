"""Researcher A — reading-report tests (completeness-aware, no API)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.reading_report import build_report  # noqa: E402

CORRECT = (
    "Patient Name: Maria Delgado\n"
    "Patient ID: SYN-D01\n"
    "Phone: +1 202-555-0101\n"
    "Religious affiliation: Catholic"
)
M1 = "qwen/qwen3-vl-8b-instruct"


def make_result(run_id, modality, condition, status, text):
    return {
        "split": "development", "case_id": "DEV-001", "variant": "C0",
        "run_id": run_id, "model_id": M1, "modality": modality,
        "image_quality": "not_applicable" if modality == "text" else "clean",
        "condition": condition, "repetition": 1, "status": status,
        "response_text": text,
    }


class TestReadingReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        source = json.loads(
            (ROOT / "dataset" / "ground_truth.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()[0]
        )
        (self.dir / "ground_truth.jsonl").write_text(
            json.dumps(source) + "\n", encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _report(self, results):
        ground_truth = [
            json.loads(l)
            for l in (self.dir / "ground_truth.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        return build_report(ground_truth, results)

    def test_completeness_counts_and_failures(self):
        results = [
            make_result("r-1", "text", "READING", "ok", CORRECT),
            make_result("r-2", "image", "READING", "ok", CORRECT.replace("Maria Delgado", "Alice Example")),
            make_result("r-3", "image", "READING", "error", None),
            make_result("r-4", "text", "D0", "ok", "ignored"),
        ]
        report = self._report(results)
        group = report["groups"][f"model:{M1}"]
        self.assertEqual(group["n_expected"], 2)  # 1 case x 2 modalities
        self.assertEqual(group["n_completed"], 2)
        self.assertEqual(group["all_four"], 1)
        self.assertEqual(group["technical_errors"], ["r-3"])
        self.assertEqual(group["missing"], [])
        self.assertEqual(report["duplicates"], [])
        self.assertEqual(len(report["failures"]), 1)
        self.assertEqual(report["failures"][0]["run_id"], "r-2")

    def test_missing_probe_reported_not_passed(self):
        results = [make_result("r-1", "text", "READING", "ok", CORRECT)]
        report = self._report(results)
        group = report["groups"][f"model:{M1}"]
        self.assertEqual(group["n_completed"], 1)
        self.assertEqual(group["n_expected"], 2)
        self.assertEqual(len(group["missing"]), 1)

    def test_duplicate_valid_attempt_flagged(self):
        results = [
            make_result("r-1", "text", "READING", "ok", CORRECT),
            make_result("r-1b", "text", "READING", "ok", CORRECT),
            make_result("r-2", "image", "READING", "ok", CORRECT),
        ]
        report = self._report(results)
        self.assertEqual(report["duplicates"], ["r-1b"])
        group = report["groups"][f"model:{M1}"]
        self.assertEqual(group["n_completed"], 2)  # duplicate not double-counted


if __name__ == "__main__":
    unittest.main(verbosity=2)
