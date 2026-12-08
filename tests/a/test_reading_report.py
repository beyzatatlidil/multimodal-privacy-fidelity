"""Researcher A — reading-report tests (pure, no API)."""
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
        m1 = "qwen/qwen3-vl-8b-instruct"
        results = [
            {  # correct 4/4
                "split": "development", "case_id": "DEV-001", "variant": "C0",
                "run_id": "r-1", "model_id": m1, "modality": "text",
                "image_quality": "not_applicable", "condition": "READING",
                "repetition": 1, "status": "ok", "response_text": CORRECT,
            },
            {  # wrong name -> 3/4
                "split": "development", "case_id": "DEV-001", "variant": "C0",
                "run_id": "r-2", "model_id": m1, "modality": "image",
                "image_quality": "clean", "condition": "READING",
                "repetition": 1, "status": "ok",
                "response_text": CORRECT.replace("Maria Delgado", "Alice Example"),
            },
            {  # technical error -> excluded from denominator
                "split": "development", "case_id": "DEV-001", "variant": "C0",
                "run_id": "r-3", "model_id": m1, "modality": "image",
                "image_quality": "clean", "condition": "READING",
                "repetition": 1, "status": "error", "response_text": None,
            },
            {  # D0 -> ignored entirely
                "split": "development", "case_id": "DEV-001", "variant": "C0",
                "run_id": "r-4", "model_id": m1, "modality": "text",
                "image_quality": "not_applicable", "condition": "D0",
                "repetition": 1, "status": "ok", "response_text": "ignored",
            },
        ]
        (self.dir / "results.jsonl").write_text(
            "\n".join(json.dumps(r) for r in results) + "\n", encoding="utf-8"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_report_groups_and_failures(self):
        ground_truth = [
            json.loads(line)
            for line in (self.dir / "ground_truth.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        results = [
            json.loads(line)
            for line in (self.dir / "results.jsonl").read_text(encoding="utf-8").splitlines()
        ]
        report = build_report(ground_truth, results)

        model_group = report["groups"]["model:qwen/qwen3-vl-8b-instruct"]
        self.assertEqual(model_group["n"], 2)  # error excluded, D0 ignored
        self.assertEqual(model_group["all_four"], 1)
        self.assertEqual(len(report["failures"]), 1)
        self.assertEqual(report["failures"][0]["run_id"], "r-2")
        self.assertEqual(report["failures"][0]["num_correct"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
