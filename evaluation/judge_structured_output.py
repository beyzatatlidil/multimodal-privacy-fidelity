"""Prepare structured output settings for judge API candidates."""

from copy import deepcopy

from evaluation.judge_parser import load_schema
from evaluation.judge_input import canonical_json, sha256_text


def build_response_format():
    """Create an API-facing copy of the canonical schema."""

    schema = deepcopy(load_schema())

    # Convert the version constant to an equivalent enum.
    version = schema["properties"]["schema_version"]
    value = version.pop("const")

    version["type"] = "string"
    version["enum"] = [value]

    # Remove the dialect declaration from the transport copy.
    schema.pop("$schema", None)

    return {
        "type": "json_schema",
        "json_schema": {
            "name": "structured_judge_response",
            "strict": True,
            "schema": schema,
        },
    }


def add_structured_output(candidate):
    """Extend an offline candidate without authorizing execution."""

    if candidate["approved_for_execution"] is not False:
        raise ValueError("Expected an unapproved offline candidate")

    if candidate["status"] != "offline_candidate":
        raise ValueError("Unexpected candidate status")

    result = deepcopy(candidate)
    request = result["request"]

    original_hash = sha256_text(canonical_json(request))

    if original_hash != candidate["request_sha256"]:
        raise ValueError("Original request hash mismatch")

    if "response_format" in request:
        raise ValueError("Structured output already configured")

    if request["provider"]["allow_fallbacks"] is not False:
        raise ValueError("Provider fallback must remain disabled")

    request["response_format"] = build_response_format()
    request["provider"]["require_parameters"] = True

    result["parent_request_sha256"] = original_hash
    result["request_sha256"] = sha256_text(
        canonical_json(request)
    )

    result["structured_output_configured"] = True
    result["approved_for_execution"] = False

    return result
