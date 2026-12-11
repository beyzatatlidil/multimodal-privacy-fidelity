"""Conservative cost estimation for judge pilot requests."""

from decimal import Decimal, ROUND_CEILING

INPUT_PRICE = Decimal("0.10")
OUTPUT_PRICE = Decimal("0.40")
MILLION = Decimal("1000000")
RESERVE = Decimal("1.20")


def estimate_request_cost(request):
    """Estimate request cost using conservative token assumptions."""

    chars = sum(
        len(message["content"])
        for message in request["messages"]
    )

    if "response_format" in request:
        import json

        chars += len(json.dumps(
            request["response_format"],
            ensure_ascii=False
        ))

    # Conservative character-based planning estimate.
    input_tokens = (
        Decimal(chars) / Decimal("2")
    ).to_integral_value(rounding=ROUND_CEILING)

    output_tokens = Decimal(request["max_tokens"])

    cost = (
        input_tokens * INPUT_PRICE
        + output_tokens * OUTPUT_PRICE
    ) / MILLION

    return cost * RESERVE


def estimate_pilot_cost(pilot):
    return sum(
        (
            estimate_request_cost(
                item["candidate"]["request"]
            )
            for item in pilot["requests"]
        ),
        Decimal("0")
    )


def check_remaining_budget(request, spent, budget):
    spent = Decimal(str(spent))
    budget = Decimal(str(budget))

    if not spent.is_finite() or spent < 0:
        raise ValueError("Invalid recorded expenditure")

    if not budget.is_finite() or budget <= 0:
        raise ValueError("Invalid budget")

    estimated = estimate_request_cost(request)

    if spent + estimated > budget:
        raise PermissionError("Insufficient remaining pilot budget")

    return estimated
