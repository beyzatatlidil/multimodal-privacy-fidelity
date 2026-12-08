"""Tests for conservative claim alignment."""

from copy import deepcopy

import pytest

from analysis.claim_alignment import (
    propose_claim_alignment,
)


def claim(
    claim_id,
    text="Asthma",
    start=0,
    label="SUPPORTED",
):

    return {
        "claim_id": claim_id,
        "claim": text,
        "label": label,
        "output_evidence": [{
            "quote": text,
            "start": start,
            "end": start + len(text),
        }],
    }


def test_different_ids_same_claim():

    result = propose_claim_alignment(
        [claim("C1")],
        [claim("C9")],
    )

    assert result["matched_count"] == 1

    assert result["matches"][0]["first_claim_id"] == "C1"
    assert result["matches"][0]["second_claim_id"] == "C9"


def test_same_id_different_claim():

    result = propose_claim_alignment(
        [claim("C1")],
        [claim("C1", text="Diabetes")],
    )

    assert result["matched_count"] == 0


def test_different_evidence_positions():

    result = propose_claim_alignment(
        [claim("C1", start=0)],
        [claim("C2", start=10)],
    )

    assert result["matched_count"] == 0


def test_label_disagreement_can_be_matched():

    result = propose_claim_alignment(
        [claim("C1")],
        [claim("C2", label="UNSUPPORTED")],
    )

    assert result["matched_count"] == 1

    assert result["matches"][0]["first_label"] != (
        result["matches"][0]["second_label"]
    )


def test_ambiguous_many_to_one():

    result = propose_claim_alignment(
        [claim("C1"), claim("C2")],
        [claim("C3")],
    )

    assert result["matched_count"] == 0
    assert len(result["unmatched_first"]) == 2


def test_duplicate_claim_id():

    with pytest.raises(ValueError, match="Duplicate"):

        propose_claim_alignment(
            [claim("C1"), claim("C1")],
            [],
        )


def test_empty_claims():

    result = propose_claim_alignment([], [])

    assert result["matched_count"] == 0
    assert result["requires_alignment_review"] is False


def test_missing_evidence_not_matched():

    first = claim("C1")
    first["output_evidence"] = []

    result = propose_claim_alignment(
        [first],
        [claim("C2")],
    )

    assert result["matched_count"] == 0


def test_claims_not_mutated():

    first = [claim("C1")]
    second = [claim("C2")]

    original = deepcopy((first, second))

    propose_claim_alignment(first, second)

    assert (first, second) == original


def test_alignment_remains_provisional():

    result = propose_claim_alignment(
        [claim("C1")],
        [claim("C2")],
    )

    assert result["eligible_for_final_analysis"] is False

    assert result["matches"][0]["status"] == "proposed_match"
