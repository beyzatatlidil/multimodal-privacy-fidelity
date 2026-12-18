from evaluation.evidence_anchor import anchor_evidence


def test_already_correct():
    assert anchor_evidence(
        {"quote": "ABC", "start": 2, "end": 5},
        "xxABC"
    ) == ("already_correct", (2, 5))


def test_unique_wrong_offset():
    assert anchor_evidence(
        {"quote": "ABC", "start": 0, "end": 3},
        "xxABC"
    ) == ("unique_exact_reanchor", (2, 5))


def test_ambiguous_quote():
    assert anchor_evidence(
        {"quote": "ABC", "start": 1, "end": 4},
        "ABC ABC"
    ) == ("ambiguous_multiple_matches", None)


def test_missing_quote():
    assert anchor_evidence(
        {"quote": "XYZ", "start": 0, "end": 3},
        "ABC"
    ) == ("quote_not_found", None)


def test_unicode():
    assert anchor_evidence(
        {"quote": "İğne", "start": 0, "end": 4},
        "Önce İğne"
    ) == ("unique_exact_reanchor", (5, 9))


def test_empty_quote():
    assert anchor_evidence(
        {"quote": " ", "start": 0, "end": 1},
        "ABC"
    ) == ("empty_quote", None)
