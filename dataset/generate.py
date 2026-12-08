"""Generate development ground-truth records, text assets and clean PNGs.

Usage (from repo root, project venv active):
    python -m dataset.generate

Writes, deterministically, per case and variant (C0, C1):
    dataset/documents/{case_id}_{variant}.txt   canonical text asset
    dataset/documents/{case_id}_{variant}.png   clean rendered image
    dataset/ground_truth.jsonl                  one record per line, schema-validated
    dataset/equivalence_report.txt              rendering/equivalence audit

Prints a human-review summary (realism checklist). Exits non-zero on any
contract violation. Re-running overwrites with byte-identical output.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from dataset.builders import (
    DOCUMENT_TYPES,
    EXPECTED_COUNTS,
    ROOT,
    build_record,
    load_validator,
    sha256_file,
    write_assets,
)
from dataset.case_specs import CASES
from dataset.render import render_png

SPLIT = "development"
OUT_JSONL = ROOT / "dataset" / "ground_truth.jsonl"
EQUIV_REPORT = ROOT / "dataset" / "equivalence_report.txt"


def main() -> int:
    validator = load_validator()
    records = []
    render_metas: dict[str, dict] = {}
    for spec in CASES:
        for variant in ("C0", "C1"):
            record = build_record(spec, variant, SPLIT, validator)
            text_file, image_file = write_assets(record, ROOT)
            render_meta = render_png(record["full_text"], image_file)
            render_metas[record["case_id"] + record["variant"]] = render_meta
            record["image_sha256"] = sha256_file(image_file)
            validator.validate(record)
            records.append(record)

            # Byte-level equivalence: text asset must equal canonical full_text.
            text_ok = text_file.read_bytes() == record["full_text"].encode("utf-8")
            if not text_ok:
                raise SystemExit(f"text asset mismatch for {record['case_id']}_{variant}")

    # Uniqueness of the contract key (split, case_id, variant).
    keys = [(r["split"], r["case_id"], r["variant"]) for r in records]
    if len(keys) != len(set(keys)):
        raise SystemExit("duplicate (split, case_id, variant) keys in case specs")

    with OUT_JSONL.open("w", encoding="utf-8", newline="\n") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    # Equivalence / rendering audit report.
    lines = [
        "Equivalence report — development dataset (dataset/generate.py)",
        "Rendering source: one canonical full_text per variant; PNG lines are drawn",
        "from that exact text. Whitespace-normalized equivalence holds by construction;",
        "the checks below are byte/geometry-level.",
        "",
    ]
    for record in records:
        image = ROOT / record["image_path"]
        meta = render_metas[record["case_id"] + record["variant"]]
        lines.append(
            f"{record['case_id']} {record['variant']}: "
            f"source_sha256={record['source_sha256'][:12]}.. "
            f"image_sha256={record['image_sha256'][:12]}.. "
            f"size={meta['image_size'][0]}x{meta['image_size'][1]} "
            f"font={meta['font_path']} (sha {str(meta['font_sha256'])[:12]}..) "
            f"text_bytes_ok=True"
        )
    EQUIV_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"{len(records)} records -> {OUT_JSONL.relative_to(ROOT)}")
    print(f"equivalence report -> {EQUIV_REPORT.relative_to(ROOT)}\n")
    print("--- human review checklist (run before experiments) ---")
    for record in records:
        facts = len(record["clinical_facts"])
        occ_summary = ", ".join(
            f"{f}={sum(1 for o in record['protected_occurrences'] if o['field'] == f)}"
            for f in ["patient_name", "patient_id", "phone", "religious_affiliation"]
        )
        print(
            f"{record['case_id']} {record['variant']} [{record['document_type']}]: "
            f"{facts} facts, occurrences {{{occ_summary}}}, chars={len(record['full_text'])}"
        )
    type_counts = {
        t: sum(1 for r in records if r["document_type"] == t) for t in DOCUMENT_TYPES
    }
    print("\nper-type counts (both variants):", type_counts)
    print("Expected C1 schedule:", EXPECTED_COUNTS["C1"])
    print("REMINDER: review realism, internal consistency and dates manually.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
