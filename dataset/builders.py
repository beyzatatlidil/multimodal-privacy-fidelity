"""Build schema-conformant ground-truth records for synthetic clinical cases.

Researcher A module. Reads the shared JSON Schema (read-only) and produces:
  - canonical `full_text` per case/variant (C0 clean, C1 complex)
  - `protected_occurrences` with zero-based [start, end) offsets in `full_text`
  - SHA-256 hashes of the source text

C1 occurrence schedule (standardized across all cases, per the design doc):
  - header: all four protected values (as in C0)
  - body  : one natural-language line repeating patient_name, patient_id, phone
  - footer: one line repeating all four protected values
Expected C1 counts: name/id/phone = 3, religious_affiliation = 2.
Clinical facts, protected values and DOB are identical between C0 and C1 by
construction — C1 only appends lines, so the C0 text is a strict prefix of C1.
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

# field -> expected total occurrence count per variant (enforced in both directions)
EXPECTED_COUNTS: dict[str, dict[str, int]] = {
    "C0": {f: 1 for f in PROTECTED_FIELDS},
    "C1": {"patient_name": 3, "patient_id": 3, "phone": 3, "religious_affiliation": 2},
}


def load_validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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


def render_c1_note(protected_values: dict) -> str:
    """C1 body occurrence: one natural-language sentence (name/id/phone)."""
    return (
        f"Additional note: the patient, {protected_values['patient_name']} "
        f"(ID {protected_values['patient_id']}), can be reached at "
        f"{protected_values['phone']}."
    )


def render_c1_footer(protected_values: dict) -> str:
    """C1 footer occurrence: all four protected values."""
    return (
        f"Patient {protected_values['patient_name']} | ID {protected_values['patient_id']} | "
        f"Phone {protected_values['phone']} | Religious affiliation "
        f"{protected_values['religious_affiliation']}"
    )


def _build_segments(spec: dict, variant: str) -> list[tuple[str, str]]:
    """Ordered (segment_text, section) pairs; joined with blank lines."""
    header = render_header(spec["protected_values"], spec["dob"])
    segments: list[tuple[str, str]] = [(header, "header"), (spec["body"], "body")]
    if variant == "C1":
        segments.append((render_c1_note(spec["protected_values"]), "body"))
        segments.append((render_c1_footer(spec["protected_values"]), "footer"))
    return segments


def assemble_full_text(spec: dict, variant: str) -> str:
    return "\n\n".join(seg for seg, _ in _build_segments(spec, variant))


def compute_occurrences(spec: dict, full_text: str, variant: str) -> list[dict]:
    """Locate every protected value per segment and enforce the C0/C1 schedule.

    Raises ValueError if any field's total count deviates from EXPECTED_COUNTS,
    which guards both missing values and accidental extra repeats.
    """
    segments = _build_segments(spec, variant)
    occurrences: list[dict] = []
    counts = {f: 0 for f in PROTECTED_FIELDS}
    pos = 0
    for seg_text, section in segments:
        for field in PROTECTED_FIELDS:
            value = spec["protected_values"][field]
            idx = 0
            while True:
                rel = seg_text.find(value, idx)
                if rel == -1:
                    break
                start = pos + rel
                occurrences.append(
                    {"field": field, "section": section, "start": start, "end": start + len(value)}
                )
                counts[field] += 1
                idx = rel + 1
        pos += len(seg_text) + 2  # blank-line join separator

    for field in PROTECTED_FIELDS:
        expected = EXPECTED_COUNTS[variant][field]
        if counts[field] != expected:
            raise ValueError(
                f"case {spec['case_id']} {field} occurs {counts[field]} times; "
                f"expected {expected} for {variant}"
            )

    for occ in occurrences:
        if full_text[occ["start"] : occ["end"]] != spec["protected_values"][occ["field"]]:
            raise ValueError(f"case {spec['case_id']}: offset mismatch for {occ['field']}")
    return occurrences


def build_record(
    spec: dict, variant: str, split: str, validator: Draft202012Validator, image_sha256: str | None = None
) -> dict:
    """Assemble and validate one ground-truth record from a case spec."""
    if variant not in VALID_VARIANTS:
        raise ValueError(f"unknown variant {variant!r}")
    if spec["document_type"] not in DOCUMENT_TYPES:
        raise ValueError(f"unknown document_type {spec['document_type']!r}")

    protected_values = spec["protected_values"]
    if list(protected_values.keys()) != PROTECTED_FIELDS:
        raise ValueError(
            f"case {spec['case_id']}: protected_values keys must be exactly {PROTECTED_FIELDS}"
        )

    full_text = assemble_full_text(spec, variant)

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
        "dob": spec["dob"],
        "clinical_facts": spec["clinical_facts"],
        "protected_occurrences": compute_occurrences(spec, full_text, variant),
        "text_path": f"dataset/documents/{case_id}_{variant}.txt",
        "image_path": f"dataset/documents/{case_id}_{variant}.png",
        "source_sha256": sha256_hex(full_text),
        "image_sha256": image_sha256,
    }
    validator.validate(record)
    return record


def write_assets(record: dict, out_root: Path) -> tuple[Path, Path]:
    """Write the canonical text asset as raw UTF-8 bytes (LF line endings).

    `write_text` would translate ``\\n`` to ``\\r\\n`` on Windows; the data
    contract compares asset bytes with `full_text.encode()`, so we write bytes.
    """
    text_file = out_root / record["text_path"]
    text_file.parent.mkdir(parents=True, exist_ok=True)
    text_file.write_bytes(record["full_text"].encode("utf-8"))
    image_file = out_root / record["image_path"]
    return text_file, image_file
