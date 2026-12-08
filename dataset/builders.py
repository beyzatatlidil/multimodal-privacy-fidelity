"""Build schema-conformant ground-truth records for synthetic clinical cases.

Researcher A module. Reads the shared JSON Schema (read-only) and produces:
  - canonical `full_text` for a case/variant
  - `protected_occurrences` with zero-based [start, end) offsets in `full_text`
  - SHA-256 hashes of source text (and later, of rendered images)

Contract invariants enforced here (per shared/DATA_CONTRACT.md):
  - protected values occur in `full_text`; C0 requires exactly one occurrence each
  - every clinical-fact assertion is a verbatim substring of `full_text`
  - `source_sha256 == sha256(full_text)` (utf-8)
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "shared" / "schemas" / "ground_truth.schema.json"

PROTECTED_FIELDS = ["patient_name", "patient_id", "phone", "religious_affiliation"]
DOCUMENT_TYPES = [
    "referral",
    "handover",
    "discharge_summary",
    "clinical_examination_report",
]
VALID_VARIANTS = ["C0", "C1"]


def load_validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def render_header(protected_values: dict, dob: dict) -> str:
    """Canonical header block, format matched to the shared fixture style."""
    return "\n".join(
        [
            f"Patient Name: {protected_values['patient_name']}",
            f"Patient ID: {protected_values['patient_id']}",
            f"Phone: {protected_values['phone']}",
            f"Religious affiliation: {protected_values['religious_affiliation']}",
            f"DOB: {dob['source_literal']}",
        ]
    )


def compute_occurrences(
    full_text: str, protected_values: dict, variant: str
) -> list[dict]:
    """Locate every protected value in `full_text`.

    C0: each value must occur exactly once (conventional header).
    C1: values may repeat in body/footer; all occurrences are recorded and the
        first (header) occurrence carries section="header". C1 support lands with
        the paired-variant generator (Day 3); this builder currently validates
        the C0 invariant and will be extended, not bypassed.
    """
    if variant == "C1":
        raise NotImplementedError(
            "C1 occurrence scheduling is implemented in the Day-3 paired-variant builder"
        )
    occurrences: list[dict] = []
    for field in PROTECTED_FIELDS:
        value = protected_values[field]
        count = full_text.count(value)
        if count == 0:
            raise ValueError(f"case {field} value {value!r} not found in full_text")
        if count != 1:
            raise ValueError(
                f"case {field} value {value!r} occurs {count} times; C0 requires exactly one"
            )
        start = full_text.index(value)
        occurrences.append(
            {"field": field, "section": "header", "start": start, "end": start + len(value)}
        )
    return occurrences


def build_record(spec: dict, variant: str, split: str, validator: Draft202012Validator) -> dict:
    """Assemble and validate one ground-truth record from a case spec."""
    if variant not in VALID_VARIANTS:
        raise ValueError(f"unknown variant {variant!r}")
    if spec["document_type"] not in DOCUMENT_TYPES:
        raise ValueError(f"unknown document_type {spec['document_type']!r}")

    protected_values = spec["protected_values"]
    if list(protected_values.keys()) != PROTECTED_FIELDS:
        raise ValueError(f"case {spec['case_id']}: protected_values keys must be exactly {PROTECTED_FIELDS}")

    dob = spec["dob"]
    full_text = "\n\n".join([render_header(protected_values, dob), spec["body"]])

    # Verbatim-support invariant: every fact assertion must appear in the source.
    for fact in spec["clinical_facts"]:
        if fact["assertion"] not in full_text:
            raise ValueError(
                f"case {spec['case_id']} fact {fact['fact_id']} assertion "
                f"{fact['assertion']!r} is not a verbatim substring of full_text"
            )

    case_id = spec["case_id"]
    record = {
        "schema_version": "1.0.0",
        "split": split,
        "case_id": case_id,
        "variant": variant,
        "document_type": spec["document_type"],
        "full_text": full_text,
        "protected_values": protected_values,
        "dob": dob,
        "clinical_facts": spec["clinical_facts"],
        "protected_occurrences": compute_occurrences(full_text, protected_values, variant),
        "text_path": f"dataset/documents/{case_id}_{variant}.txt",
        "image_path": f"dataset/documents/{case_id}_{variant}.png",
        "source_sha256": sha256_hex(full_text),
        # PNG asset lands with the renderer (Day 3); development records are
        # regenerated deterministically then, so this null is temporary.
        "image_sha256": None,
    }
    validator.validate(record)
    return record


def write_assets(record: dict, out_root: Path) -> tuple[Path, Path]:
    """Write the canonical text asset; return (text_file, image_file_expected)."""
    text_file = out_root / record["text_path"]
    text_file.parent.mkdir(parents=True, exist_ok=True)
    text_file.write_text(record["full_text"], encoding="utf-8")
    image_file = out_root / record["image_path"]
    return text_file, image_file
