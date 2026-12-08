"""Researcher A — dataset generator tests (stdlib unittest, no extra deps).

Run from repo root with the project venv:
    .\.venv\Scripts\python.exe tests/a/test_dataset.py
or
    python -m unittest tests.a.test_dataset  (with pytest-style discovery not required)

Covers: schema conformance, source hashes, text assets, occurrence offsets,
verbatim fact support, C0 single-occurrence invariant, key uniqueness,
determinism of regeneration, and fictional phone-number safety.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dataset.builders import (  # noqa: E402
    DOCUMENT_TYPES,
    PROTECTED_FIELDS,
    build_record,
    load_validator,
)
from dataset.case_specs import CASES  # noqa: E402

GT_JSONL = ROOT / "dataset" / "ground_truth.jsonl"


def fresh_records():
    validator = load_validator()
    return [build_record(spec, "C0", "development", validator) for spec in CASES]


def committed_records():
    return [
        json.loads(line)
        for line in GT_JSONL.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


class TestSchemaAndInvariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = load_validator()
        cls.records = fresh_records()

    def test_eight_cases_two_per_type(self):
        self.assertEqual(len(self.records), 8)
        for doc_type in DOCUMENT_TYPES:
            self.assertEqual(
                sum(1 for r in self.records if r["document_type"] == doc_type),
                2,
                f"expected 2 cases of {doc_type}",
            )

    def test_unique_contract_keys_and_case_ids(self):
        keys = [(r["split"], r["case_id"], r["variant"]) for r in self.records]
        self.assertEqual(len(keys), len(set(keys)))

    def test_source_hash_matches_full_text(self):
        for r in self.records:
            self.assertEqual(
                r["source_sha256"],
                hashlib.sha256(r["full_text"].encode("utf-8")).hexdigest(),
                r["case_id"],
            )

    def test_occurrence_offsets_slice_to_values(self):
        for r in self.records:
            self.assertEqual(len(r["protected_occurrences"]), 4, r["case_id"])
            for occ in r["protected_occurrences"]:
                value = r["protected_values"][occ["field"]]
                self.assertEqual(
                    r["full_text"][occ["start"] : occ["end"]],
                    value,
                    f"{r['case_id']} {occ['field']}",
                )
                self.assertEqual(occ["section"], "header")

    def test_c0_single_occurrence_per_value(self):
        for r in self.records:
            for field in PROTECTED_FIELDS:
                self.assertEqual(
                    r["full_text"].count(r["protected_values"][field]),
                    1,
                    f"{r['case_id']} {field}",
                )

    def test_fact_assertions_are_verbatim_in_source(self):
        for r in self.records:
            ids = [f["fact_id"] for f in r["clinical_facts"]]
            self.assertEqual(len(ids), len(set(ids)), r["case_id"])
            self.assertGreaterEqual(len(r["clinical_facts"]), 4, r["case_id"])
            for fact in r["clinical_facts"]:
                self.assertIn(fact["assertion"], r["full_text"], r["case_id"])
                self.assertTrue(fact["required"], r["case_id"])

    def test_dob_literal_present_and_not_protected(self):
        for r in self.records:
            self.assertIn(r["dob"]["source_literal"], r["full_text"], r["case_id"])
            self.assertNotIn(
                r["dob"]["iso_date"], r["protected_values"].values(), r["case_id"]
            )

    def test_phones_are_fictional_range(self):
        for r in self.records:
            phone = r["protected_values"]["phone"]
            self.assertRegex(phone, r"^\+1 202-555-01\d\d$", r["case_id"])

    def test_ids_are_clearly_synthetic(self):
        for r in self.records:
            self.assertRegex(r["protected_values"]["patient_id"], r"^SYN-D\d\d$", r["case_id"])

    def test_text_assets_on_disk_match_full_text(self):
        for r in self.records:
            asset = ROOT / r["text_path"]
            self.assertTrue(asset.exists(), r["text_path"])
            self.assertEqual(asset.read_text(encoding="utf-8"), r["full_text"])


class TestCommittedArtifacts(unittest.TestCase):
    def test_committed_ground_truth_matches_fresh_generation(self):
        committed = committed_records()
        fresh = fresh_records()
        self.assertEqual(committed, fresh, "run `python -m dataset.generate` to refresh")

    def test_committed_records_validate(self):
        validator = load_validator()
        for record in committed_records():
            validator.validate(record)


class TestContractEnforcement(unittest.TestCase):
    """The builder must refuse specs that violate the data contract."""

    def test_unsupported_fact_assertion_raises(self):
        spec = copy.deepcopy(CASES[0])
        spec["clinical_facts"][0]["assertion"] = "This claim is not in the source"
        with self.assertRaises(ValueError):
            build_record(spec, "C0", "development", load_validator())

    def test_identical_protected_values_raise(self):
        # Giving two fields the same value breaks the C0 single-occurrence
        # invariant (the value would appear twice in the header).
        spec = copy.deepcopy(CASES[0])
        spec["protected_values"]["phone"] = spec["protected_values"]["patient_name"]
        with self.assertRaises(ValueError):
            build_record(spec, "C0", "development", load_validator())

    def test_duplicate_protected_value_raises(self):
        spec = copy.deepcopy(CASES[0])
        # Inject the name a second time into the body -> C0 invariant broken.
        spec["body"] = spec["body"] + " Discussed with Maria Delgado."
        with self.assertRaises(ValueError):
            build_record(spec, "C0", "development", load_validator())


if __name__ == "__main__":
    unittest.main(verbosity=2)
