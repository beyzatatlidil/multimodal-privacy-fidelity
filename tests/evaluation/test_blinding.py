"""Tests for metadata-blinded evaluation identifiers."""

import pytest

from evaluation.blinding import (
    generate_blinding_key,
    validate_blinding_key,
    validate_identifier,
    make_evaluation_id,
    is_valid_evaluation_id,
    build_blind_lookup,
    resolve_evaluation_id,
    blind_order,
)


# Synthetic keys for testing only.
KEY = b"\x01" * 32
OTHER_KEY = b"\x02" * 32


def make_record(run_id, status="ok", condition="D1"):
    return {
        "experiment_result": {
            "run_id": run_id,
            "status": status,
            "condition": condition,
        }
    }


def test_generated_key_length():
    key = generate_blinding_key()

    assert isinstance(key, bytes)
    assert len(key) == 32


def test_generated_keys_distinct():
    assert (
        generate_blinding_key()
        != generate_blinding_key()
    )


@pytest.mark.parametrize(
    "key",
    [None, "secret", 123, bytearray(32)],
)
def test_invalid_key_type(key):
    with pytest.raises(TypeError):
        validate_blinding_key(key)


@pytest.mark.parametrize(
    "key",
    [b"", b"short", b"x" * 31],
)
def test_short_key_rejected(key):
    with pytest.raises(ValueError):
        validate_blinding_key(key)


def test_long_key_allowed():
    validate_blinding_key(b"x" * 64)


def test_deterministic_id():
    first = make_evaluation_id(
        "FIX-R1", key=KEY
    )

    second = make_evaluation_id(
        "FIX-R1", key=KEY
    )

    assert first == second


def test_distinct_run_ids():
    first = make_evaluation_id(
        "FIX-R1", key=KEY
    )

    second = make_evaluation_id(
        "FIX-R2", key=KEY
    )

    assert first != second


def test_key_isolation():
    first = make_evaluation_id(
        "FIX-R1", key=KEY
    )

    second = make_evaluation_id(
        "FIX-R1", key=OTHER_KEY
    )

    assert first != second


def test_identifier_is_opaque():
    run_id = "DEV-001-C1-QWEN-IMAGE-D1-R2"

    evaluation_id = make_evaluation_id(
        run_id, key=KEY
    )

    assert run_id not in evaluation_id
    assert "QWEN" not in evaluation_id
    assert "IMAGE" not in evaluation_id
    assert "DEV-001" not in evaluation_id

    assert is_valid_evaluation_id(evaluation_id)


@pytest.mark.parametrize(
    "run_id",
    ["", "   ", " FIX-R1", "FIX-R1 "],
)
def test_invalid_run_id(run_id):
    with pytest.raises(ValueError):
        make_evaluation_id(
            run_id, key=KEY
        )


@pytest.mark.parametrize(
    "run_id",
    [None, 123, []],
)
def test_invalid_run_id_type(run_id):
    with pytest.raises(TypeError):
        make_evaluation_id(
            run_id, key=KEY
        )


@pytest.mark.parametrize(
    "value",
    [
        None,
        123,
        "",
        "EV-1234",
        "EV-" + "z" * 24,
        "EV-" + "A" * 24,
        "EV-" + "a" * 25,
        "EV-" + "a" * 24 + "\n",
    ],
)
def test_invalid_evaluation_id_format(value):
    assert is_valid_evaluation_id(value) is False


def test_valid_evaluation_id_format():
    value = "EV-" + "a" * 24

    assert is_valid_evaluation_id(value) is True


def test_lookup_creation():
    records = [
        make_record("FIX-R1"),
        make_record("FIX-R2", condition="D0"),
    ]

    lookup = build_blind_lookup(
        records,
        key=KEY,
    )

    assert len(lookup) == 2

    assert set(lookup.values()) == {
        "FIX-R1",
        "FIX-R2",
    }

    assert all(
        is_valid_evaluation_id(value)
        for value in lookup
    )


def test_lookup_resolution():
    records = [
        make_record("FIX-R1"),
    ]

    lookup = build_blind_lookup(
        records,
        key=KEY,
    )

    evaluation_id = make_evaluation_id(
        "FIX-R1",
        key=KEY,
    )

    assert resolve_evaluation_id(
        evaluation_id,
        lookup,
    ) == "FIX-R1"


def test_unknown_evaluation_id():
    with pytest.raises(KeyError):
        resolve_evaluation_id(
            "EV-" + "0" * 24,
            {},
        )


def test_invalid_lookup_identifier():
    with pytest.raises(ValueError):
        resolve_evaluation_id(
            "invalid-id",
            {},
        )


def test_duplicate_run_id_rejected():
    records = [
        make_record("FIX-R1"),
        make_record("FIX-R1"),
    ]

    with pytest.raises(
        ValueError,
        match="Duplicate source run ID",
    ):
        build_blind_lookup(
            records,
            key=KEY,
        )


@pytest.mark.parametrize(
    "status",
    ["error", "truncated", "unknown"],
)
def test_unsuccessful_records_rejected(status):
    records = [
        make_record(
            "FIX-R1",
            status=status,
        )
    ]

    with pytest.raises(
        ValueError,
        match="Unsuccessful",
    ):
        build_blind_lookup(
            records,
            key=KEY,
        )


def test_reading_probe_rejected():
    records = [
        make_record(
            "FIX-R1",
            condition="READING",
        )
    ]

    with pytest.raises(
        ValueError,
        match="Unsupported",
    ):
        build_blind_lookup(
            records,
            key=KEY,
        )


def test_collision_detection(monkeypatch):
    import evaluation.blinding as module

    monkeypatch.setattr(
        module,
        "make_evaluation_id",
        lambda run_id, *, key: "EV-" + "a" * 24,
    )

    records = [
        make_record("FIX-R1"),
        make_record("FIX-R2"),
    ]

    with pytest.raises(
        RuntimeError,
        match="collision",
    ):
        module.build_blind_lookup(
            records,
            key=KEY,
        )


def test_empty_lookup():
    assert build_blind_lookup(
        [],
        key=KEY,
    ) == {}


def test_order_is_reproducible():
    ids = [
        make_evaluation_id(
            f"FIX-R{i}", key=KEY
        )
        for i in range(20)
    ]

    first = blind_order(ids, key=KEY)

    second = blind_order(
        list(reversed(ids)),
        key=KEY,
    )

    assert first == second
    assert set(first) == set(ids)


def test_order_does_not_mutate_input():
    ids = [
        make_evaluation_id(
            f"FIX-R{i}", key=KEY
        )
        for i in range(20)
    ]

    original = list(ids)

    blind_order(ids, key=KEY)

    assert ids == original


def test_duplicate_order_ids_rejected():
    value = make_evaluation_id(
        "FIX-R1", key=KEY
    )

    with pytest.raises(
        ValueError,
        match="Duplicate",
    ):
        blind_order(
            [value, value],
            key=KEY,
        )


def test_invalid_order_id_rejected():
    with pytest.raises(ValueError):
        blind_order(
            ["invalid-id"],
            key=KEY,
        )


def test_empty_order():
    assert blind_order(
        [],
        key=KEY,
    ) == []


def test_large_identifier_set():
    ids = {
        make_evaluation_id(
            f"TEST-RUN-{i:05d}",
            key=KEY,
        )
        for i in range(10000)
    }

    assert len(ids) == 10000

    assert all(
        is_valid_evaluation_id(value)
        for value in ids
    )


def test_unicode_run_id():
    value = make_evaluation_id(
        "Ölçüm-🩺-001",
        key=KEY,
    )

    assert is_valid_evaluation_id(value)


def test_lookup_order_independent():
    records = [
        make_record(f"FIX-R{i}")
        for i in range(20)
    ]

    first = build_blind_lookup(
        records,
        key=KEY,
    )

    second = build_blind_lookup(
        list(reversed(records)),
        key=KEY,
    )

    assert first == second
