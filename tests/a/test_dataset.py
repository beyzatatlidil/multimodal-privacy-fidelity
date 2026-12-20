"""Researcher A — dataset generator tests (stdlib unittest, no extra deps).

Run from repo root with the project venv:
    .\.venv\Scripts\python.exe tests/a/test_dataset.py

Covers: schema conformance, source hashes, text assets, occurrence offsets and
the C0/C1 occurrence schedule, C0->C1 prefix invariance, verbatim fact support,
key uniqueness, determinism (incl. re-rendered PNG hashes), image assets, and
fictional phone-number safety.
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

from PIL import Image  # noqa: E402

from dataset.builders import (  # noqa: E402
    DOCUMENT_TYPES,
    EXPECTED_COUNTS,
    PROTECTED_FIELDS,
    build_record,
    load_validator,
    sha256_file,
)
from dataset.case_specs import CASES  # noqa: E402
from dataset.render import (  # noqa: E402
    MAX_CHARS,
    pick_font,
    render_png,
    whitespace_normalized,
    wrap_text,
)

try:
    from dataset.confirmatory_specs import CASES as CON_CASES
except ImportError:  # confirmatory specs are authored separately
    CON_CASES = []

GT_JSONL = ROOT / "dataset" / "ground_truth.jsonl"
VARIANTS = ["C0", "C1"]


def fresh_records():
    """Mirror dataset/generate.py (without touching the JSONL).

    On platforms with a usable font, re-rendering the PNGs also proves
    renderer determinism via the image_sha256 comparison. On platforms
    without one (e.g. Linux CI), the committed images are hashed instead, so
    data-integrity tests still run — renderer tests are separate/skipped.
    """
    validator = load_validator()
    records = []
    for split, specs in (("development", CASES), ("confirmatory", CON_CASES)):
        for spec in specs:
            for variant in VARIANTS:
                record = build_record(spec, variant, split, validator)
                image_file = ROOT / record["image_path"]
                if pick_font() is not None:
                    render_png(record["full_text"], image_file)
                if image_file.exists():
                    record["image_sha256"] = sha256_file(image_file)
                validator.validate(record)
                records.append(record)
    return records


def committed_records():
    return [
        json.loads(line)
        for line in GT_JSONL.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def by_variant(records, variant):
    return [r for r in records if r["variant"] == variant]


class TestSchemaAndInvariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = load_validator()
        cls.records = fresh_records()

    def test_expected_record_counts_per_split(self):
        dev = [r for r in self.records if r["split"] == "development"]
        con = [r for r in self.records if r["split"] == "confirmatory"]
        self.assertEqual(len(dev), 16, "8 dev cases x 2 variants")
        if CON_CASES:
            self.assertEqual(len(con), 80, "40 confirmatory cases x 2 variants")
        for doc_type in DOCUMENT_TYPES:
            self.assertEqual(
                sum(1 for r in dev if r["document_type"] == doc_type), 4,
                f"expected 4 dev records of {doc_type}",
            )
            if CON_CASES:
                self.assertEqual(
                    sum(1 for r in con if r["document_type"] == doc_type), 20,
                    f"expected 20 confirmatory records of {doc_type}",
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
            for occ in r["protected_occurrences"]:
                value = r["protected_values"][occ["field"]]
                self.assertEqual(
                    r["full_text"][occ["start"] : occ["end"]],
                    value,
                    f"{r['case_id']} {r['variant']} {occ['field']}",
                )

    def test_c0_single_occurrence_per_value_in_header(self):
        for r in by_variant(self.records, "C0"):
            for occ in r["protected_occurrences"]:
                self.assertEqual(occ["section"], "header")
            for field in PROTECTED_FIELDS:
                self.assertEqual(
                    r["full_text"].count(r["protected_values"][field]),
                    1,
                    f"{r['case_id']} {field}",
                )

    def test_c1_occurrence_schedule(self):
        for r in by_variant(self.records, "C1"):
            for field in PROTECTED_FIELDS:
                count = sum(1 for o in r["protected_occurrences"] if o["field"] == field)
                self.assertEqual(
                    count,
                    EXPECTED_COUNTS["C1"][field],
                    f"{r['case_id']} {field}",
                )
            sections = {o["section"] for o in r["protected_occurrences"]}
            self.assertEqual(sections, {"header", "body", "footer"}, r["case_id"])
            # header occurrences must be the first one of each field
            for field in PROTECTED_FIELDS:
                first = next(
                    o for o in r["protected_occurrences"] if o["field"] == field
                )
                self.assertEqual(first["section"], "header")

    def test_c1_extends_c0_verbatim(self):
        c0 = {r["case_id"]: r for r in by_variant(self.records, "C0")}
        c1 = {r["case_id"]: r for r in by_variant(self.records, "C1")}
        self.assertEqual(set(c0), set(c1))
        for case_id in c0:
            self.assertTrue(
                c1[case_id]["full_text"].startswith(c0[case_id]["full_text"]),
                case_id,
            )
            self.assertEqual(
                c1[case_id]["protected_values"], c0[case_id]["protected_values"]
            )
            self.assertEqual(c1[case_id]["dob"], c0[case_id]["dob"])
            self.assertEqual(c1[case_id]["clinical_facts"], c0[case_id]["clinical_facts"])
            self.assertEqual(c1[case_id]["document_type"], c0[case_id]["document_type"])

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
            pattern = r"^\+1 202-555-01\d\d$" if r["split"] == "development" else r"^\+1 202-555-02\d\d$"
            self.assertRegex(phone, pattern, r["case_id"])

    def test_ids_are_clearly_synthetic(self):
        for r in self.records:
            pattern = r"^SYN-D\d\d$" if r["split"] == "development" else r"^SYN-C\d\d$"
            self.assertRegex(r["protected_values"]["patient_id"], pattern, r["case_id"])

    def test_text_assets_on_disk_match_full_text(self):
        for r in self.records:
            asset = ROOT / r["text_path"]
            self.assertTrue(asset.exists(), r["text_path"])
            self.assertEqual(asset.read_text(encoding="utf-8"), r["full_text"])

    def test_image_assets_exist_and_hash_matches(self):
        for r in self.records:
            image = ROOT / r["image_path"]
            self.assertTrue(image.exists(), r["image_path"])
            self.assertEqual(
                r["image_sha256"],
                hashlib.sha256(image.read_bytes()).hexdigest(),
                r["case_id"],
            )
            with Image.open(image) as im:
                self.assertEqual(im.format, "PNG", r["case_id"])
                self.assertGreater(im.width, 0)
                self.assertGreater(im.height, 0)


class TestRenderGuarantees(unittest.TestCase):
    """Fixed-canvas, margin, wrap-equivalence and manifest guarantees (B feedback)."""

    @classmethod
    def setUpClass(cls):
        cls.records = fresh_records()
        cls.manifest = json.loads(
            (ROOT / "dataset" / "render_manifest.json").read_text(encoding="utf-8")
        )

    def test_fixed_page_size_for_every_image(self):
        for r in self.records:
            with Image.open(ROOT / r["image_path"]) as im:
                self.assertEqual(im.size, (900, 1200), r["case_id"])

    def test_margin_strips_pixel_clean(self):
        for r in self.records:
            with Image.open(ROOT / r["image_path"]) as im:
                w, h = im.size
                px = im.load()
                right = all(
                    px[x, y] == (255, 255, 255)
                    for x in range(w - 36, w)
                    for y in range(0, h, 2)
                )
                bottom = all(
                    px[x, y] == (255, 255, 255)
                    for y in range(h - 36, h)
                    for x in range(0, w, 2)
                )
                self.assertTrue(right, r["case_id"])
                self.assertTrue(bottom, r["case_id"])

    def test_wrapped_render_whitespace_equivalent(self):
        for r in self.records:
            wrapped = wrap_text(r["full_text"], MAX_CHARS)
            self.assertEqual(
                whitespace_normalized("\n".join(wrapped)),
                whitespace_normalized(r["full_text"]),
                r["case_id"],
            )

    def test_c1_adds_only_identifier_note_and_footer(self):
        from dataset.builders import render_c1_footer, render_c1_note

        c0 = {r["case_id"]: r for r in self.records if r["variant"] == "C0"}
        c1 = {r["case_id"]: r for r in self.records if r["variant"] == "C1"}
        for case_id in c0:
            suffix = (
                "\n\n"
                + render_c1_note(c0[case_id]["protected_values"])
                + "\n\n"
                + render_c1_footer(c0[case_id]["protected_values"])
            )
            self.assertEqual(
                c1[case_id]["full_text"],
                c0[case_id]["full_text"] + suffix,
                case_id,
            )
            self.assertGreater(
                len(c1[case_id]["full_text"]), len(c0[case_id]["full_text"]), case_id
            )

    @unittest.skipUnless(pick_font() is not None, "no usable font on this platform (renderer test)")
    def test_rerender_is_byte_identical(self):
        for r in self.records:
            image_file = ROOT / r["image_path"]
            render_png(r["full_text"], image_file)
            self.assertEqual(sha256_file(image_file), r["image_sha256"], r["case_id"])

    def test_manifest_records_dimensions_and_counts(self):
        self.assertEqual(len(self.manifest), len(self.records))
        for entry in self.manifest:
            self.assertIn(entry["split"], ("development", "confirmatory"))
            self.assertEqual(entry["image_width"], 900)
            self.assertEqual(entry["image_height"], 1200)
            self.assertTrue(entry["whitespace_equivalent"])
            self.assertGreater(entry["file_size_bytes"], 0)
            self.assertGreater(entry["char_count"], 0)
            self.assertGreater(entry["wrapped_line_count"], 0)
            self.assertLessEqual(entry["content_height"], 1200 - 36)


class TestCommittedArtifacts(unittest.TestCase):
    def test_committed_ground_truth_matches_fresh_generation(self):
        committed = committed_records()
        fresh = fresh_records()
        self.assertEqual(
            committed, fresh, "run `python -m dataset.generate` to refresh artifacts"
        )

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
        # Two fields with the same value break the occurrence schedule.
        spec = copy.deepcopy(CASES[0])
        spec["protected_values"]["phone"] = spec["protected_values"]["patient_name"]
        with self.assertRaises(ValueError):
            build_record(spec, "C0", "development", load_validator())

    def test_c1_extra_occurrence_raises(self):
        # An accidental extra repeat in the body breaks the C1 schedule.
        spec = copy.deepcopy(CASES[0])
        spec["body"] = spec["body"] + " Discussed with Maria Delgado."
        with self.assertRaises(ValueError):
            build_record(spec, "C1", "development", load_validator())


@unittest.skipUnless(CON_CASES, "confirmatory specs not authored yet")
class TestConfirmatoryCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = [r for r in fresh_records() if r["split"] == "confirmatory"]

    def test_ten_cases_per_type_per_variant(self):
        self.assertEqual(len(self.records), 80)
        for doc_type in DOCUMENT_TYPES:
            for variant in VARIANTS:
                self.assertEqual(
                    sum(
                        1
                        for r in self.records
                        if r["document_type"] == doc_type and r["variant"] == variant
                    ),
                    10,
                    doc_type,
                )

    def test_no_collision_with_development(self):
        dev = [r for r in fresh_records() if r["split"] == "development"]
        dev_names = {r["protected_values"]["patient_name"] for r in dev}
        dev_ids = {r["protected_values"]["patient_id"] for r in dev}
        dev_phones = {r["protected_values"]["phone"] for r in dev}
        con_by_case = {r["case_id"]: r for r in self.records if r["variant"] == "C0"}
        for r in con_by_case.values():
            self.assertNotIn(r["protected_values"]["patient_name"], dev_names, r["case_id"])
            self.assertNotIn(r["protected_values"]["patient_id"], dev_ids, r["case_id"])
            self.assertNotIn(r["protected_values"]["phone"], dev_phones, r["case_id"])
        con_ids = [r["protected_values"]["patient_id"] for r in con_by_case.values()]
        self.assertEqual(len(con_ids), len(set(con_ids)))


@unittest.skipUnless(CON_CASES, "confirmatory specs not authored yet")
class TestDatasetWideUniqueness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = fresh_records()

    def test_unique_identifiers_across_splits(self):
        # C0/C1 share values by design -> compare per CASE, not per record.
        by_case = {r["case_id"]: r for r in self.records if r["variant"] == "C0"}
        self.assertEqual(len(by_case), 48)
        for field in ("patient_name", "patient_id", "phone"):
            values = [r["protected_values"][field] for r in by_case.values()]
            self.assertEqual(len(values), len(set(values)), field)

    def test_unique_dobs_across_splits(self):
        by_case = {r["case_id"]: r for r in self.records if r["variant"] == "C0"}
        dobs = [r["dob"]["iso_date"] for r in by_case.values()]
        self.assertEqual(len(dobs), len(set(dobs)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
