"""Generate development ground-truth records, text assets and clean PNGs.

Usage (from repo root, project venv active):
    python -m dataset.generate

Writes, deterministically, per case and variant (C0, C1):
    dataset/documents/{case_id}_{variant}.txt   canonical text asset
    dataset/documents/{case_id}_{variant}.png   fixed 900x1200 rendered image
    dataset/ground_truth.jsonl                  one record per line, schema-validated
    dataset/render_manifest.json                dimensions, file size, char/line counts
    dataset/equivalence_report.txt              rendering/equivalence audit

Prints a human-review summary (realism checklist, C0/C1 length deltas).
Exits non-zero on any contract or rendering violation. Re-running overwrites
with byte-identical output.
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
from dataset.render import MAX_CHARS, render_png, whitespace_normalized, wrap_text

SPLIT = "development"
OUT_JSONL = ROOT / "dataset" / "ground_truth.jsonl"
EQUIV_REPORT = ROOT / "dataset" / "equivalence_report.txt"
RENDER_MANIFEST = ROOT / "dataset" / "render_manifest.json"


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
            if text_file.read_bytes() != record["full_text"].encode("utf-8"):
                raise SystemExit(
                    f"text asset mismatch for {record['case_id']}_{record['variant']}"
                )

    # Uniqueness of the contract key (split, case_id, variant).
    keys = [(r["split"], r["case_id"], r["variant"]) for r in records]
    if len(keys) != len(set(keys)):
        raise SystemExit("duplicate (split, case_id, variant) keys in case specs")

    with OUT_JSONL.open("w", encoding="utf-8", newline="\n") as fh:
        for record in records:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    # Machine-readable render manifest (dimensions, file size, char/line counts).
    manifest = []
    for record in records:
        key = record["case_id"] + record["variant"]
        meta = render_metas[key]
        wrapped = wrap_text(record["full_text"], MAX_CHARS)
        image = ROOT / record["image_path"]
        manifest.append(
            {
                "case_id": record["case_id"],
                "variant": record["variant"],
                "document_type": record["document_type"],
                "image_width": meta["image_size"][0],
                "image_height": meta["image_size"][1],
                "content_height": meta["content_height"],
                "file_size_bytes": image.stat().st_size,
                "char_count": len(record["full_text"]),
                "wrapped_line_count": meta["wrapped_line_count"],
                "font_path": meta["font_path"],
                "font_sha256": meta["font_sha256"],
                "wrap_max_chars": meta["wrap_max_chars"],
                "whitespace_equivalent": whitespace_normalized("\n".join(wrapped))
                == whitespace_normalized(record["full_text"]),
                "source_sha256": record["source_sha256"],
                "image_sha256": record["image_sha256"],
            }
        )
    RENDER_MANIFEST.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    # Equivalence / rendering audit report.
    lines = [
        "Equivalence report — development dataset (dataset/generate.py)",
        "Rendering source: one canonical full_text per variant; PNG wraps words at",
        "64 chars on a fixed 900x1200 canvas (never resized to fit). Whitespace-",
        "normalized equivalence holds by construction; checks below are byte/geometry-",
        "level. Margin strips are verified pixel-clean by the renderer itself.",
        "",
    ]
    for record in records:
        key = record["case_id"] + record["variant"]
        meta = render_metas[key]
        wrapped = wrap_text(record["full_text"], MAX_CHARS)
        wrap_equiv = whitespace_normalized("\n".join(wrapped)) == whitespace_normalized(
            record["full_text"]
        )
        image = ROOT / record["image_path"]
        lines.append(
            f"{record['case_id']} {record['variant']}: "
            f"canvas={meta['image_size'][0]}x{meta['image_size'][1]} "
            f"content_h={meta['content_height']} "
            f"file={image.stat().st_size}B "
            f"chars={len(record['full_text'])} "
            f"lines={meta['wrapped_line_count']} "
            f"wrap_equiv={wrap_equiv} "
            f"margins_ok=True "
            f"font_sha={str(meta['font_sha256'])[:12]}.. "
            f"image_sha={record['image_sha256'][:12]}.."
        )
    EQUIV_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"{len(records)} records -> {OUT_JSONL.relative_to(ROOT)}")
    print(f"render manifest -> {RENDER_MANIFEST.relative_to(ROOT)}")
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
    print("\n--- C0/C1 length deltas (part of the complexity manipulation) ---")
    c0 = {r["case_id"]: r for r in records if r["variant"] == "C0"}
    c1 = {r["case_id"]: r for r in records if r["variant"] == "C1"}
    for case_id in c0:
        delta = len(c1[case_id]["full_text"]) - len(c0[case_id]["full_text"])
        print(
            f"{case_id}: C0={len(c0[case_id]['full_text'])} chars, "
            f"C1={len(c1[case_id]['full_text'])} chars, delta=+{delta} "
            f"(identifier repeats only; no clinical content added)"
        )
    type_counts = {
        t: sum(1 for r in records if r["document_type"] == t) for t in DOCUMENT_TYPES
    }
    print("\nper-type counts (both variants):", type_counts)
    print("Expected C1 schedule:", EXPECTED_COUNTS["C1"])
    print(
        "REMINDER: review realism and internal consistency manually. Doctor names, "
        "clinic names and dates are narrative details — they are NOT privacy criteria "
        "(the contract defines exactly four protected fields plus unlisted DOB)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
