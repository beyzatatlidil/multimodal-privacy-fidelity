"""Local, separate storage of annotation submissions."""

import json
import os
import re
from pathlib import Path

from evaluation.judge_input import (
    canonical_json,
    sha256_text,
)


EVALUATOR_PATTERN = re.compile(
    r"[A-Za-z0-9_-]{1,64}"
)

HASH_PATTERN = re.compile(r"[0-9a-f]{64}")


def validate_evaluator_id(evaluator_id):

    if (
        not isinstance(evaluator_id, str)
        or EVALUATOR_PATTERN.fullmatch(evaluator_id)
        is None
    ):
        raise ValueError("Invalid evaluator identifier")


def save_submission(
    directory,
    submission,
    *,
    evaluator_id,
):
    """Store one submission without overwriting another."""

    validate_evaluator_id(evaluator_id)

    if submission["evaluator_id"] != evaluator_id:
        raise ValueError("Evaluator ID mismatch")

    package_hash = submission["package_sha256"]

    if (
        not isinstance(package_hash, str)
        or HASH_PATTERN.fullmatch(package_hash) is None
    ):
        raise ValueError("Invalid package hash")

    root = Path(directory)

    root.mkdir(
        parents=True,
        exist_ok=True,
        mode=0o700,
    )

    filename = (
        package_hash
        + "__"
        + evaluator_id
        + ".json"
    )

    path = root / filename

    content = canonical_json(submission)

    envelope = {
        "submission_sha256": sha256_text(content),
        "submission": submission,
    }

    serialized = canonical_json(envelope) + "\n"

    descriptor = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )

    with os.fdopen(
        descriptor,
        "w",
        encoding="utf-8",
    ) as stream:
        stream.write(serialized)
        stream.flush()
        os.fsync(stream.fileno())

    return path


def load_submission(path):
    """Read a submission and verify its content hash."""

    envelope = json.loads(
        Path(path).read_text(encoding="utf-8")
    )

    if set(envelope) != {
        "submission_sha256",
        "submission",
    }:
        raise ValueError("Invalid submission envelope")

    submission = envelope["submission"]

    actual_hash = sha256_text(
        canonical_json(submission)
    )

    if actual_hash != envelope["submission_sha256"]:
        raise ValueError("Submission hash mismatch")

    return submission
