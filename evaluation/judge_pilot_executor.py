"""Controlled execution of approved development judge pilots."""

import json
from pathlib import Path
from decimal import Decimal

from evaluation.judge_pilot_guard import validate_approval
from evaluation.judge_pilot_budget import (
    estimate_pilot_cost,
    check_remaining_budget,
)
from evaluation.judge_http_client import send_request
from evaluation.judge_response_metadata import (
    extract_response_metadata,
)


def execute_pilot(pilot, approval, output_dir, *, transport=send_request):
    budget = validate_approval(approval, pilot)

    if estimate_pilot_cost(pilot) > budget:
        raise PermissionError("Insufficient total pilot budget")

    output_dir = Path(output_dir)
    output_dir.mkdir(mode=0o700, parents=True, exist_ok=False)

    spent = Decimal("0")

    def save(name, data):
        path = output_dir / name
        with path.open("x") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        path.chmod(0o600)

    for index, item in enumerate(pilot["requests"], 1):
        candidate = item["candidate"]
        request = candidate["request"]

        check_remaining_budget(request, spent, budget)

        save(f"{index:02d}_attempt.json", {
            "evaluation_id": item["evaluation_id"],
            "request_sha256": candidate["request_sha256"],
            "status": "attempt_started",
        })

        response = transport(request)

        save(f"{index:02d}_response.json", response)

        metadata = extract_response_metadata(response)

        save(f"{index:02d}_metadata.json", metadata)

        if not metadata["billing_verified"]:
            raise RuntimeError("Unknown cost; pilot stopped")

        spent += Decimal(metadata["cost_usd"])

        if spent > budget:
            raise RuntimeError("Budget exceeded; pilot stopped")

        if not metadata["response_complete"]:
            raise RuntimeError("Incomplete response; pilot stopped")

    summary = {
        "completed_requests": len(pilot["requests"]),
        "total_cost_usd": str(spent),
        "eligible_for_final_analysis": False,
    }

    save("summary.json", summary)

    return summary
