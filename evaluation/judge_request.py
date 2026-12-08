"""Offline preparation of judge API request candidates."""

from copy import deepcopy

from evaluation.judge_input import (
    canonical_json,
    sha256_text,
)

from evaluation.provenance import (
    verify_artifact_provenance,
)


def prepare_judge_request(
    prepared,
    *,
    model_id,
    provider,
    temperature=0.0,
    max_tokens,
):
    """Prepare an offline request without network access."""

    for field, value in (
        ("model_id", model_id),
        ("provider", provider),
    ):

        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Invalid {field}")

    if (
        isinstance(temperature, bool)
        or not isinstance(temperature, (int, float))
        or not 0 <= temperature <= 2
    ):
        raise ValueError("Invalid temperature")

    if type(max_tokens) is not int or max_tokens <= 0:
        raise ValueError("Invalid token limit")

    provenance = prepared["provenance"]

    verify_artifact_provenance(provenance)

    messages = deepcopy(prepared["messages"])

    if sha256_text(canonical_json(messages)) != (
        provenance["judge_messages_sha256"]
    ):
        raise ValueError("Judge message hash mismatch")

    request = {
        "model": model_id,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "provider": {
            "order": [provider],
            "allow_fallbacks": False,
        },
    }

    return {
        "request_version": "0.1.0",
        "request": request,
        "provenance": deepcopy(provenance),
        "request_sha256": sha256_text(
            canonical_json(request)
        ),
        "status": "offline_candidate",
        "approved_for_execution": False,
    }


def execute_judge_request(*args, **kwargs):
    """Remain locked pending protocol and budget approval."""

    raise RuntimeError(
        "Judge API execution is locked. "
        "Model capability, provider policy, "
        "protocol and budget approval are pending."
    )
