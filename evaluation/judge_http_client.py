"""Low-level OpenRouter HTTP transport for approved judge pilots."""

import json
import os
import urllib.request
import urllib.error


API_URL = "https://openrouter.ai/api/v1/chat/completions"


class JudgeTransportError(RuntimeError):
    """Transport failure without exposing credentials."""


def send_request(request_data, *, timeout=120):
    """Send one request. No automatic retry.

    Must only be called through the approved pilot executor.
    """

    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()

    if not api_key:
        raise PermissionError("OpenRouter API key is missing")

    payload = json.dumps(
        request_data,
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    request = urllib.request.Request(
        API_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=timeout,
        ) as response:
            raw = response.read()

    except urllib.error.HTTPError as exc:
        raise JudgeTransportError(
            f"HTTP failure: {exc.code}"
        ) from None

    except (urllib.error.URLError, TimeoutError):
        raise JudgeTransportError(
            "Network failure or timeout; billing status unknown"
        ) from None

    try:
        result = json.loads(raw)

    except (json.JSONDecodeError, UnicodeDecodeError):
        raise JudgeTransportError(
            "Invalid JSON response"
        ) from None

    if not isinstance(result, dict):
        raise JudgeTransportError(
            "Unexpected response structure"
        )

    return result
