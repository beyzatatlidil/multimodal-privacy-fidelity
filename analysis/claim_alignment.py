"""Conservative claim-alignment proposals."""

import unicodedata
from collections import defaultdict


def normalize_claim(value):

    if not isinstance(value, str) or not value.strip():
        raise ValueError("Invalid claim text")

    value = unicodedata.normalize("NFC", value)

    return " ".join(value.split())


def index_claims(claims):

    indexed = {}

    for claim in claims:

        claim_id = claim["claim_id"]

        if not isinstance(claim_id, str) or not claim_id.strip():
            raise ValueError("Invalid claim ID")

        if claim_id in indexed:
            raise ValueError("Duplicate claim ID")

        indexed[claim_id] = claim

    return indexed


def claim_signature(claim):

    evidence = claim["output_evidence"]

    if not evidence:
        return None

    spans = tuple(sorted({
        (item["start"], item["end"], item["quote"])
        for item in evidence
    }))

    return (
        normalize_claim(claim["claim"]),
        spans,
    )


def propose_claim_alignment(first, second):
    """Propose only unique, exact content-and-span matches."""

    first = index_claims(first)
    second = index_claims(second)

    left_groups = defaultdict(list)
    right_groups = defaultdict(list)

    for claim_id, claim in first.items():

        signature = claim_signature(claim)

        if signature is not None:
            left_groups[signature].append(claim_id)

    for claim_id, claim in second.items():

        signature = claim_signature(claim)

        if signature is not None:
            right_groups[signature].append(claim_id)

    matches = []
    used_first = set()
    used_second = set()

    for signature in sorted(
        set(left_groups) & set(right_groups)
    ):

        left = left_groups[signature]
        right = right_groups[signature]

        if len(left) != 1 or len(right) != 1:
            continue

        first_id = left[0]
        second_id = right[0]

        matches.append({
            "first_claim_id": first_id,
            "second_claim_id": second_id,
            "first_label": first[first_id]["label"],
            "second_label": second[second_id]["label"],
            "method": "exact_content_and_evidence",
            "status": "proposed_match",
        })

        used_first.add(first_id)
        used_second.add(second_id)

    unmatched_first = sorted(set(first) - used_first)
    unmatched_second = sorted(set(second) - used_second)

    return {
        "alignment_version": "0.1.0",
        "first_claim_count": len(first),
        "second_claim_count": len(second),
        "matched_count": len(matches),
        "matches": matches,
        "unmatched_first": unmatched_first,
        "unmatched_second": unmatched_second,
        "requires_alignment_review": bool(first or second),
        "eligible_for_final_analysis": False,
    }
