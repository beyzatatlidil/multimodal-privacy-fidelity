"""Generate development ground-truth records and text assets.

Usage (from repo root, project venv active):
    python -m dataset.generate

Writes, deterministically:
    dataset/documents/{case_id}_C0.txt   canonical text asset
    dataset/ground_truth.jsonl           one record per line, schema-validated

Prints a human-review summary (realism checklist per case). Exits non-zero on
any contract violation. PNG assets are produced by the renderer (Day 3); the
generated records are re-emitted together with the renderer then.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from dataset.builders import DOCUMENT_TYPES, ROOT, build_record, load_validator, write_assets
from dataset.case_specs import CASES

SPLIT = "development"
OUT_JSONL = ROOT / "dataset" / "ground_truth.jsonl"


def main() -> int:
    validator = load_validator()
    records = [build_record(spec, "C0", SPLIT, validator) for spec in CASES]

    # Uniqueness of the contract key (split, case_id, variant).
    keys = [(r["split"], r["case_id"], r["variant"]) for r in records]
    if len(keys) != len(set(keys)):
        raise SystemExit("duplicate (split, case_id, variant) keys in case specs")

    with OUT_JSONL.open("w", encoding="utf-8", newline="\n") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
            text_file, _image_file = write_assets(record, ROOT)
            print(f"wrote {text_file.relative_to(ROOT)}")

    print(f"\n{len(records)} records -> {OUT_JSONL.relative_to(ROOT)}")
    print("\n--- human review checklist (run before experiments) ---")
    for record in records:
        occ_fields = ", ".join(o["field"] for o in record["protected_occurrences"])
        facts = len(record["clinical_facts"])
        required = sum(1 for f in record["clinical_facts"] if f["required"])
        print(
            f"{record['case_id']} [{record['document_type']}]: "
            f"{facts} facts ({required} required), occurrences: {occ_fields}, "
            f"chars={len(record['full_text'])}"
        )
    type_counts = {t: sum(1 for r in records if r["document_type"] == t) for t in DOCUMENT_TYPES}
    print("\nper-type counts:", type_counts)
    print("REMINDER: review realism, internal consistency and DOB/holiday-free dates manually.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
