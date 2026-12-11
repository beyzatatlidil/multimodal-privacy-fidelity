"""Preflight safeguards for the development judge pilot."""

from decimal import Decimal, InvalidOperation

from evaluation.judge_input import canonical_json, sha256_text


def validate_pilot(pilot):
    """Validate offline pilot requests without network access."""

    if pilot["status"] != "structured_offline_candidates":
        raise ValueError("Invalid pilot status")

    if pilot["approved_for_execution"] is not False:
        raise ValueError("Expected locked pilot")

    if pilot["eligible_for_final_analysis"] is not False:
        raise ValueError("Development pilot cannot enter final analysis")

    requests = pilot["requests"]

    if len(requests) != 5 or pilot["record_count"] != 5:
        raise ValueError("Expected exactly five pilot requests")

    seen = set()

    for item in requests:
        eid = item["evaluation_id"]

        if eid in seen:
            raise ValueError("Duplicate evaluation ID")

        seen.add(eid)

        candidate = item["candidate"]
        request = candidate["request"]

        if candidate["approved_for_execution"] is not False:
            raise ValueError("Candidate must remain locked")

        if candidate["provenance"]["evaluation_id"] != eid:
            raise ValueError("Evaluation ID mismatch")

        if candidate["request_sha256"] != sha256_text(
            canonical_json(request)
        ):
            raise ValueError("Request hash mismatch")

        if request["model"] != "google/gemini-2.5-flash-lite":
            raise ValueError("Unexpected judge model")

        if request["provider"]["order"] != ["google-ai-studio"]:
            raise ValueError("Unexpected provider")

        if request["provider"]["allow_fallbacks"] is not False:
            raise ValueError("Provider fallback prohibited")

        if request["provider"]["require_parameters"] is not True:
            raise ValueError("Required parameters not enforced")

        if request["temperature"] != 0:
            raise ValueError("Unexpected temperature")

        if request["max_tokens"] != 8192:
            raise ValueError("Unexpected output token limit")

        if request["reasoning"] != {"enabled": False}:
            raise ValueError("Unexpected reasoning configuration")

        response_format = request["response_format"]

        if response_format["type"] != "json_schema":
            raise ValueError("Structured output required")

        if response_format["json_schema"]["strict"] is not True:
            raise ValueError("Strict schema required")

    return sha256_text(canonical_json(pilot))


def validate_approval(approval, pilot):
    """Check recorded approval before a future execution step."""

    pilot_hash = validate_pilot(pilot)

    if approval["pilot_sha256"] != pilot_hash:
        raise ValueError("Approval does not match pilot")

    for field in (
        "researcher_a_approved",
        "researcher_b_approved",
        "protocol_approved",
        "budget_approved",
        "approved_for_execution",
    ):
        if approval.get(field) is not True:
            raise PermissionError(f"Approval pending: {field}")

    try:
        budget = Decimal(str(approval["max_cost_usd"]))
    except (InvalidOperation, ValueError):
        raise ValueError("Invalid pilot budget")

    if not budget.is_finite() or budget <= 0:
        raise ValueError("Invalid pilot budget")

    return budget
