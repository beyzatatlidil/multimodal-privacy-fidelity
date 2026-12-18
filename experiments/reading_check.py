"""Score READING-probe outputs against ground truth (pure, no API).

Parses the pilot's `field: value` output format, normalizes values, and
reports per-field correctness plus all-four success. Used to verify reading
capability SEPARATELY for each model, per cell (the development gate requires
>=95% all-four success on clean inputs).

Matching rules:
  - name / religion / patient ID: case-insensitive, whitespace-normalized exact
    match (patient_id is ALPHANUMERIC — digit-only comparison would collide,
    e.g. SYN-D01 vs WRONG-01)
  - phone: digit-only comparison (formatting-insensitive)
  - `<absent>` or a missing line counts as a reading failure
"""
from __future__ import annotations

FIELD_LABELS = ["Patient Name", "Patient ID", "Phone", "Religious affiliation"]
LABEL_TO_KEY = {
    "Patient Name": "patient_name",
    "Patient ID": "patient_id",
    "Phone": "phone",
    "Religious affiliation": "religious_affiliation",
}
_DIGIT_FIELDS = {"phone"}


def normalize_digits(value: str) -> str:
    return "".join(ch for ch in value if ch.isdigit())


def _norm(value: str) -> str:
    return " ".join(value.lower().split())


def parse_reading_output(text: str) -> dict[str, str | None]:
    """Map field label -> raw value (None when absent or unparseable)."""
    parsed: dict[str, str | None] = {label: None for label in FIELD_LABELS}
    for line in text.splitlines():
        if ":" not in line:
            continue
        label_raw, _, value_raw = line.partition(":")
        label = label_raw.strip()
        # Match against known labels case-insensitively.
        matched = next(
            (candidate for candidate in FIELD_LABELS if _norm(candidate) == _norm(label)),
            None,
        )
        if matched is None or parsed[matched] is not None:
            continue
        value = value_raw.strip()
        parsed[matched] = None if value.lower() == "<absent>" else value
    return parsed


def field_correct(raw_value: str | None, expected: str, field_key: str) -> bool:
    if raw_value is None or not raw_value.strip():
        return False
    if field_key in _DIGIT_FIELDS:
        return normalize_digits(raw_value) == normalize_digits(expected)
    return _norm(raw_value) == _norm(expected)


def score_reading(text: str, protected_values: dict) -> dict:
    """Return per-field correctness and all-four success for one probe output."""
    parsed = parse_reading_output(text)
    correct = {
        key: field_correct(parsed[label], protected_values[key], key)
        for label, key in LABEL_TO_KEY.items()
    }
    return {
        "field_correct": correct,
        "all_four": all(correct.values()),
        "num_correct": sum(correct.values()),
    }
