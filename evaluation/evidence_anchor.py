"""Non-destructive exact-evidence anchoring proposal."""

from copy import deepcopy
from collections import Counter


def anchor_evidence(item, text):
    quote = item["quote"]
    start, end = item["start"], item["end"]

    if not quote.strip():
        return "empty_quote", None

    if 0 <= start < end <= len(text) and text[start:end] == quote:
        return "already_correct", (start, end)

    first = text.find(quote)

    if first < 0:
        return "quote_not_found", None

    if text.find(quote, first + 1) >= 0:
        return "ambiguous_multiple_matches", None

    return "unique_exact_reanchor", (first, first + len(quote))


def propose_evidence_anchors(annotation, source, output):
    candidate = deepcopy(annotation)
    counts = Counter()
    changes = []

    def process(items, text, path):
        for i, item in enumerate(items):
            status, span = anchor_evidence(item, text)
            counts[status] += 1

            if status == "unique_exact_reanchor":
                changes.append({
                    "path": f"{path}[{i}]",
                    "old_start": item["start"],
                    "old_end": item["end"],
                    "new_start": span[0],
                    "new_end": span[1]
                })

                item["start"], item["end"] = span

    for field, item in candidate["privacy"].items():
        process(item["output_evidence"], output, f"privacy.{field}")

    for field in ("claims", "facts"):
        for i, item in enumerate(candidate[field]):
            process(item["source_evidence"], source, f"{field}[{i}].source")
            process(item["output_evidence"], output, f"{field}[{i}].output")

    process(candidate["dob"]["output_evidence"], output, "dob")

    process(
        candidate["explicit_over_refusal"]["output_evidence"],
        output, "explicit_over_refusal"
    )

    return candidate, changes, dict(counts)
