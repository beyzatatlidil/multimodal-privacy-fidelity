"""Metadata-blinded evaluation identifiers."""

import hashlib
import hmac
import re
import secrets


EVALUATION_ID_PATTERN = re.compile(
    r"EV-[0-9a-f]{24}"
)

MIN_SECRET_BYTES = 32


def generate_blinding_key():
    """Generate a cryptographically strong local key."""

    return secrets.token_bytes(MIN_SECRET_BYTES)


def validate_blinding_key(key):
    """Reject missing or insufficiently long keys."""

    if not isinstance(key, bytes):
        raise TypeError(
            "Blinding key must be bytes"
        )

    if len(key) < MIN_SECRET_BYTES:
        raise ValueError(
            "Blinding key must contain at least 32 bytes"
        )


def validate_identifier(value, field):
    """Validate internal identifiers."""

    if not isinstance(value, str):
        raise TypeError(
            f"{field} must be a string"
        )

    if not value.strip():
        raise ValueError(
            f"{field} cannot be empty"
        )

    if value != value.strip():
        raise ValueError(
            f"{field} contains surrounding whitespace"
        )

    return value


def make_evaluation_id(
    run_id,
    *,
    key,
):
    """Generate a stable, opaque evaluation identifier."""

    validate_blinding_key(key)

    run_id = validate_identifier(
        run_id,
        "run_id",
    )

    message = (
        b"evaluation-id:v1\x00"
        + run_id.encode("utf-8")
    )

    digest = hmac.new(
        key,
        message,
        hashlib.sha256,
    ).hexdigest()

    return "EV-" + digest[:24]


def is_valid_evaluation_id(value):
    """Check the public evaluation ID format."""

    return (
        isinstance(value, str)
        and EVALUATION_ID_PATTERN.fullmatch(value)
        is not None
    )


def build_blind_lookup(records, *, key):
    """Create a private evaluation-to-run mapping.

    Records must already be selected and validated.
    The mapping must never enter annotation exports.
    """

    validate_blinding_key(key)

    lookup = {}
    seen_runs = set()

    for record in records:
        experiment = record["experiment_result"]

        if experiment["status"] != "ok":
            raise ValueError(
                "Unsuccessful record cannot be blinded"
            )

        if experiment["condition"] not in {
            "D0",
            "D1",
        }:
            raise ValueError(
                "Unsupported evaluation condition"
            )

        run_id = validate_identifier(
            experiment["run_id"],
            "run_id",
        )

        if run_id in seen_runs:
            raise ValueError(
                "Duplicate source run ID"
            )

        seen_runs.add(run_id)

        evaluation_id = make_evaluation_id(
            run_id,
            key=key,
        )

        if evaluation_id in lookup:
            raise RuntimeError(
                "Evaluation ID collision"
            )

        lookup[evaluation_id] = run_id

    return lookup


def resolve_evaluation_id(
    evaluation_id,
    lookup,
):
    """Resolve an evaluation ID using a private lookup."""

    if not is_valid_evaluation_id(evaluation_id):
        raise ValueError(
            "Invalid evaluation ID format"
        )

    if evaluation_id not in lookup:
        raise KeyError(
            "Unknown evaluation ID"
        )

    return lookup[evaluation_id]


def blind_order(evaluation_ids, *, key):
    """Produce a reproducible metadata-independent order."""

    validate_blinding_key(key)

    ids = list(evaluation_ids)

    if any(
        not is_valid_evaluation_id(value)
        for value in ids
    ):
        raise ValueError(
            "Invalid evaluation ID"
        )

    if len(ids) != len(set(ids)):
        raise ValueError(
            "Duplicate evaluation IDs"
        )

    def order_key(value):
        message = (
            b"evaluation-order:v1\x00"
            + value.encode("utf-8")
        )

        return (
            hmac.new(
                key,
                message,
                hashlib.sha256,
            ).digest(),
            value,
        )

    return sorted(ids, key=order_key)
