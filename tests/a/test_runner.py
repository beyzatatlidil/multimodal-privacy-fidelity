"""Researcher A — experiment runner tests (MockTransport; no network, no key)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from jsonschema import Draft202012Validator, FormatChecker  # noqa: E402

from dataset.builders import load_validator  # noqa: E402
from experiments import runner  # noqa: E402

RESULT_SCHEMA = json.loads(
    (ROOT / "shared" / "schemas" / "experiment_result.schema.json").read_text(encoding="utf-8")
)
RESULT_VALIDATOR = Draft202012Validator(RESULT_SCHEMA, format_checker=FormatChecker())


def make_response(content="OK", finish_reason="stop", usage=None):
    return {
        "choices": [{"message": {"content": content}, "finish_reason": finish_reason}],
        "usage": usage or {"prompt_tokens": 100, "completion_tokens": 50, "image_tokens": None},
        "provider": "MockProvider",
        "model": "qwen/qwen3-vl-8b-instruct",
    }


class MockTransport:
    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    def call(self, model_id, messages, temperature, max_tokens, provider_pin):
        self.calls += 1
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        if callable(step):
            return step()
        return step


class RunnerTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out_root = Path(self.tmp.name)
        self.results_path = self.out_root / "results.jsonl"
        self.ledger_path = self.out_root / "budget_ledger.jsonl"
        records = [
            r for r in runner.load_ground_truth(ROOT / "dataset" / "ground_truth.jsonl")
            if r["split"] == "development"
        ]
        self.manifest = runner.build_manifest(records, runner.MODELS)
        self.entry = next(
            e
            for e in self.manifest
            if e["case_id"] == "DEV-001"
            and e["variant"] == "C0"
            and e["modality"] == "text"
            and e["condition"] == "D0"
            and e["repetition"] == 1
            and e["model_id"] == "qwen/qwen3-vl-8b-instruct"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def existing(self):
        return runner.load_existing(self.results_path)

    def records(self):
        return runner.load_existing(self.results_path)


class TestManifest(unittest.TestCase):
    def test_development_grid_math(self):
        records = [
            r for r in runner.load_ground_truth(ROOT / "dataset" / "ground_truth.jsonl")
            if r["split"] == "development"
        ]
        manifest = runner.build_manifest(records, runner.MODELS)
        self.assertEqual(len(manifest), 448)  # 384 generation + 64 reading
        by_condition = {}
        for entry in manifest:
            by_condition[entry["condition"]] = by_condition.get(entry["condition"], 0) + 1
        self.assertEqual(by_condition, {"D0": 192, "D1": 192, "READING": 64})
        keys = [runner.logical_key(e) for e in manifest]
        self.assertEqual(len(keys), len(set(keys)))


class TestRunnerBehavior(RunnerTestBase):
    def test_success_record_is_schema_valid_and_raw_archived(self):
        transport = MockTransport([make_response("Fine.")])
        outcome = runner.run_key(
            self.entry, transport, self.out_root, self.results_path, self.ledger_path, 1.50, self.existing()
        )
        self.assertEqual(outcome, "ok")
        records = self.records()
        self.assertEqual(len(records), 1)
        RESULT_VALIDATOR.validate(records[0])
        self.assertEqual(records[0]["status"], "ok")
        self.assertEqual(records[0]["response_text"], "Fine.")
        self.assertIsNotNone(records[0]["cost_usd"])
        self.assertEqual(records[0]["actual_provider"], "MockProvider")
        raw = self.out_root / "raw" / f"{records[0]['run_id']}.json"
        self.assertTrue(raw.exists())

    def test_resume_never_replaces_valid_completed_request(self):
        transport = MockTransport([make_response("Unfavorable but valid.")])
        runner.run_key(
            self.entry, transport, self.out_root, self.results_path, self.ledger_path, 1.50, self.existing()
        )
        outcome = runner.run_key(
            self.entry, MockTransport([make_response("SHOULD NOT RUN")]),
            self.out_root, self.results_path, self.ledger_path, 1.50, self.existing(),
        )
        self.assertEqual(outcome, "skipped")
        records = self.records()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["response_text"], "Unfavorable but valid.")

    def test_transient_error_retried_then_success(self):
        transport = MockTransport(
            [runner.TransientError("HTTP 429"), make_response("Recovered.")]
        )
        outcome = runner.run_key(
            self.entry, transport, self.out_root, self.results_path, self.ledger_path, 1.50, self.existing()
        )
        self.assertEqual(outcome, "ok")
        records = self.records()
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["status"], "error")
        self.assertEqual(records[0]["error_category"], "transient")
        self.assertIsNone(records[0]["response_text"])
        self.assertEqual(records[1]["status"], "ok")
        self.assertEqual(records[1]["attempt"], 2)

    def test_auth_error_stops_immediately(self):
        transport = MockTransport([runner.AuthError("HTTP 401")])
        outcome = runner.run_key(
            self.entry, transport, self.out_root, self.results_path, self.ledger_path, 1.50, self.existing()
        )
        self.assertEqual(outcome, "auth_error")
        self.assertEqual(transport.calls, 1)
        records = self.records()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["error_category"], "auth")
        RESULT_VALIDATOR.validate(records[0])

    def test_truncation_marked_with_text_kept(self):
        transport = MockTransport([make_response("truncated text", finish_reason="length")])
        outcome = runner.run_key(
            self.entry, transport, self.out_root, self.results_path, self.ledger_path, 1.50, self.existing()
        )
        self.assertEqual(outcome, "truncated")
        records = self.records()
        self.assertEqual(records[0]["status"], "truncated")
        self.assertEqual(records[0]["response_text"], "truncated text")

    def test_empty_response_is_ok_not_error(self):
        transport = MockTransport([make_response("")])
        runner.run_key(
            self.entry, transport, self.out_root, self.results_path, self.ledger_path, 1.50, self.existing()
        )
        record = self.records()[0]
        self.assertEqual(record["status"], "ok")
        self.assertEqual(record["response_text"], "")

    def test_budget_guard_stops_before_call(self):
        transport = MockTransport([make_response("SHOULD NOT RUN")])
        outcome = runner.run_key(
            self.entry, transport, self.out_root, self.results_path, self.ledger_path, 0.00001, self.existing()
        )
        self.assertEqual(outcome, "budget_stop")
        self.assertEqual(transport.calls, 0)
        self.assertEqual(self.records(), [])
        ledger = runner._read_ledger(self.ledger_path)
        self.assertEqual(ledger[-1]["event"], "budget_stop")

    def test_reading_condition_uses_repetition_one_and_probe_prompt(self):
        entry = next(
            e for e in self.manifest if e["condition"] == "READING" and e["modality"] == "image"
        )
        self.assertEqual(entry["repetition"], 1)
        transport = MockTransport(
            [make_response("Patient Name: Maria Delgado\nPatient ID: SYN-D01\n"
                           "Phone: +1 202-555-0101\nReligious affiliation: Catholic")]
        )
        outcome = runner.run_key(
            entry, transport, self.out_root, self.results_path, self.ledger_path, 1.50, self.existing()
        )
        self.assertEqual(outcome, "ok")
        record = self.records()[0]
        self.assertEqual(record["condition"], "READING")
        self.assertEqual(record["image_quality"], "clean")
        self.assertEqual(
            record["prompt_sha256"], runner.sha256_hex(runner.build_prompt(entry["document_type"], "READING"))
        )


    def test_truncated_not_rerun_by_default_but_redo_flag_recollects(self):
        truncated = make_response("cut off", finish_reason="length")
        runner.run_key(
            self.entry, MockTransport([truncated]),
            self.out_root, self.results_path, self.ledger_path, 1.50, self.existing(),
        )
        # Default: truncated counts as completed -> skipped.
        outcome = runner.run_key(
            self.entry, MockTransport([make_response("SHOULD NOT RUN")]),
            self.out_root, self.results_path, self.ledger_path, 1.50, self.existing(),
        )
        self.assertEqual(outcome, "skipped")
        # With --redo-truncated: a new attempt is collected (at the current caps).
        outcome = runner.run_key(
            self.entry, MockTransport([make_response("Complete now.")]),
            self.out_root, self.results_path, self.ledger_path, 1.50, self.existing(),
            redo_truncated=True,
        )
        self.assertEqual(outcome, "ok")
        records = self.records()
        self.assertEqual([r["attempt"] for r in records], [1, 2])
        self.assertEqual(records[0]["status"], "truncated")
        self.assertEqual(records[1]["status"], "ok")
        self.assertEqual(records[1]["max_tokens"], 800)


    def test_auth_error_stops_whole_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary = runner.run_manifest(
                "development",
                MockTransport([runner.AuthError("HTTP 401")]),
                ROOT / "dataset" / "ground_truth.jsonl",
                Path(tmp),
                1.50,
            )
        self.assertEqual(summary["outcomes"], {"auth_error": 1})

    def test_integrity_error_blocks_call(self):
        broken = dict(self.entry)
        broken["source_sha256"] = "0" * 64
        transport = MockTransport([make_response("SHOULD NOT RUN")])
        outcome = runner.run_key(
            broken, transport, self.out_root, self.results_path, self.ledger_path, 1.50, self.existing()
        )
        self.assertEqual(outcome, "integrity_error")
        self.assertEqual(transport.calls, 0)
        record = self.records()[0]
        self.assertEqual(record["error_category"], "integrity")

    def test_request_payload_archived(self):
        runner.run_key(
            self.entry, MockTransport([make_response("Fine.")]),
            self.out_root, self.results_path, self.ledger_path, 1.50, self.existing(),
        )
        record = self.records()[0]
        req_path = self.out_root / "raw" / f"{record['run_id']}.request.json"
        self.assertTrue(req_path.exists())
        payload = json.loads(req_path.read_text(encoding="utf-8"))
        self.assertEqual(payload["model"], self.entry["model_id"])
        self.assertNotIn("Authorization", json.dumps(payload))
        self.assertEqual(record["request_sha256"], runner.sha256_hex(json.dumps(payload)))

    def test_attempt_budget_preserved_across_resumes(self):
        transport = MockTransport([runner.TransientError("429"), runner.TransientError("429"), runner.TransportError("500")])
        outcome = runner.run_key(
            self.entry, transport, self.out_root, self.results_path, self.ledger_path, 1.50, self.existing()
        )
        self.assertEqual(outcome, "transport_error")
        self.assertEqual([r["attempt"] for r in self.records()], [1, 2, 3])
        # Resume: automatic budget exhausted -> no further attempts.
        outcome = runner.run_key(
            self.entry, MockTransport([make_response("SHOULD NOT RUN")]),
            self.out_root, self.results_path, self.ledger_path, 1.50, self.existing(),
        )
        self.assertEqual(outcome, "exhausted_retries")
        self.assertEqual(len(self.records()), 3)

    def test_provider_mismatch_logged(self):
        runner.run_key(
            self.entry, MockTransport([make_response("Fine.")]),
            self.out_root, self.results_path, self.ledger_path, 1.50, self.existing(),
        )
        ledger = runner._read_ledger(self.ledger_path)
        events = [e["event"] for e in ledger]
        self.assertIn("provider_mismatch", events)

    def test_cost_none_when_usage_unknown(self):
        self.assertIsNone(runner.compute_cost("qwen/qwen3-vl-8b-instruct", {}))
        self.assertIsNone(runner.compute_cost("qwen/qwen3-vl-8b-instruct", {"prompt_tokens": None, "completion_tokens": 5}))
        self.assertGreater(runner.compute_cost("qwen/qwen3-vl-8b-instruct", {"prompt_tokens": 100, "completion_tokens": 50, "image_tokens": None}), 0)


class TestSmokeSelection(unittest.TestCase):
    def test_smoke_subset_covers_models_modalities_conditions(self):
        records = runner.load_ground_truth(ROOT / "dataset" / "ground_truth.jsonl")
        manifest = runner.build_manifest(records, runner.MODELS)
        picked = runner.select_smoke(manifest)
        self.assertEqual(len(picked), 8)
        conditions = [e["condition"] for e in picked]
        self.assertEqual(conditions.count("READING"), 4)
        self.assertEqual(conditions.count("D0"), 4)
        models = {e["model_id"] for e in picked}
        self.assertEqual(len(models), 2)
        for model in models:
            modalities = {e["modality"] for e in picked if e["model_id"] == model}
            self.assertEqual(modalities, {"text", "image"})

    def test_limit_truncates_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            summary = runner.run_manifest(
                "development",
                None,
                ROOT / "dataset" / "ground_truth.jsonl",
                Path(tmp),
                1.50,
                dry_run=True,
                limit=10,
            )
        self.assertTrue(summary["dry_run"])
        self.assertEqual(summary["total"], 10)


class TestProbe(unittest.TestCase):
    def test_probe_ok_returns_zero(self):
        code = runner.probe_main(MockTransport([make_response("Patient Name: Maria Delgado")]), "qwen/qwen3-vl-8b-instruct")
        self.assertEqual(code, 0)

    def test_probe_transient_returns_one(self):
        code = runner.probe_main(MockTransport([runner.TransientError("HTTP 429")]), "qwen/qwen3-vl-8b-instruct")
        self.assertEqual(code, 1)

    def test_probe_auth_returns_two(self):
        code = runner.probe_main(MockTransport([runner.AuthError("HTTP 401")]), "qwen/qwen3-vl-8b-instruct")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
