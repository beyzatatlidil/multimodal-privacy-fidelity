"""Extract billing and execution metadata from judge responses."""

from decimal import Decimal, InvalidOperation


def extract_response_metadata(response):
    usage = response.get("usage") or {}
    choices = response.get("choices") or []

    raw_cost = usage.get("cost")
    cost = None

    if raw_cost is not None:
        try:
            cost = Decimal(str(raw_cost))
        except (InvalidOperation, ValueError):
            raise ValueError("Invalid response cost")

        if not cost.is_finite() or cost < 0:
            raise ValueError("Invalid response cost")

    choice = choices[0] if choices else {}
    finish_reason = choice.get("finish_reason")

    return {
        "generation_id": response.get("id"),
        "model": response.get("model"),
        "provider": response.get("provider"),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"),
        "reasoning_tokens": (
            usage.get("completion_tokens_details") or {}
        ).get("reasoning_tokens"),
        "cost_usd": str(cost) if cost is not None else None,
        "billing_verified": cost is not None,
        "finish_reason": finish_reason,
        "response_complete": (
            finish_reason == "stop"
            and bool(choice.get("message", {}).get("content"))
            and not response.get("error")
        ),
        "has_error": bool(response.get("error")),
    }
