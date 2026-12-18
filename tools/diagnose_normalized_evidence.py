import json
import re

from pathlib import Path
from collections import Counter

from evaluation.evidence_anchor import propose_evidence_anchors
from evaluation.judge_parser import parse_judge_response
from evaluation.judge_input import sha256_text

root = Path.home() / "Projects/Backups/Thesis_Daily_Reports/DAY_13_BATCH"

manifest = json.loads(
    (root / "gemini_batch_manifest.json").read_text()
)

counts = Counter()
results = Counter()
errors = Counter()

def normalized_with_mapping(text):
    chars = []
    spans = []

    for match in re.finditer(r"\s+|\S", text):
        value = match.group()
        chars.append(" " if value.isspace() else value)
        spans.append((match.start(), match.end()))

    return "".join(chars), spans

def check(items, text):
    normalized, spans = normalized_with_mapping(text)

    for item in items:
        quote = item["quote"]
        start, end = item["start"], item["end"]

        if 0 <= start < end <= len(text) and text[start:end] == quote:
            continue

        # Exact but ambiguous quotes are not automatically resolved.
        if quote in text:
            counts["exact_ambiguous"] += 1
            continue

        query = " ".join(quote.split())

        if not query:
            counts["empty"] += 1
            continue

        first = normalized.find(query)

        if first < 0:
            counts["still_not_found"] += 1
            continue

        if normalized.find(query, first + 1) >= 0:
            counts["normalized_ambiguous"] += 1
            continue

        new_start = spans[first][0]
        new_end = spans[first + len(query) - 1][1]

        literal = text[new_start:new_end]

        assert " ".join(literal.split()) == query

        counts["unique_whitespace_match"] += 1

        # Simulation in memory only.
        item["start"] = new_start
        item["end"] = new_end
        item["quote"] = literal

for request in manifest["requests"]:
    eid = request["evaluation_id"]

    user = request["payload"]["contents"][0]["parts"][0]["text"]
    data = json.loads(user.split("\n", 1)[1])

    source = data["canonical_source_text"]
    output = data["generated_response_text"]

    assert sha256_text(source) == request["provenance"]["source_sha256"]
    assert sha256_text(output) == request["provenance"]["response_sha256"]

    original = json.loads(
        (root / "results" / f"{eid}.json").read_text()
    )["annotation"]

    candidate, _, _ = propose_evidence_anchors(
        original, source, output
    )

    for item in candidate["privacy"].values():
        check(item["output_evidence"], output)

    for field in ("claims", "facts"):
        for item in candidate[field]:
            check(item["source_evidence"], source)
            check(item["output_evidence"], output)

    check(candidate["dob"]["output_evidence"], output)

    check(
        candidate["explicit_over_refusal"]["output_evidence"],
        output
    )

    try:
        parse_judge_response(
            json.dumps(candidate, ensure_ascii=False),
            evaluation_id=eid,
            ground_truth={
                "full_text": source,
                "clinical_facts": data["clinical_facts"]
            },
            output_text=output
        )

        results["strict_pass"] += 1

    except Exception as exc:
        results["strict_fail"] += 1

        reason = re.sub(r"\[\d+\]", "[*]", str(exc))
        errors[reason] += 1

report = {
    "development_records": 36,
    "additional_evidence_diagnostics": dict(counts),
    "results": dict(results),
    "remaining_errors": dict(errors),
    "original_records_modified": 0,
    "api_calls": 0
}

path = root / "normalized_evidence_diagnostic.json"

path.write_text(json.dumps(report, indent=2))

print(json.dumps(report, indent=2))
