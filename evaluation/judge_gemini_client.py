"""Direct Gemini API adapter for development judge evaluation."""

import json
import os
import urllib.request
import urllib.error

from copy import deepcopy
from evaluation.judge_http_client import JudgeTransportError


MODEL = "gemini-3.5-flash-lite"

API_URL = (
    "https://generativelanguage.googleapis.com"
    f"/v1beta/models/{MODEL}:generateContent"
)


def build_gemini_request(request_data):
    """Convert existing offline judge requests to Gemini format."""

    messages = request_data["messages"]

    system_parts = []
    user_parts = []

    for message in messages:
        part = {"text": message["content"]}

        if message["role"] == "system":
            system_parts.append(part)
        elif message["role"] == "user":
            user_parts.append(part)
        else:
            raise ValueError("Unexpected message role")

    if not system_parts or not user_parts:
        raise ValueError("Missing judge instructions or input")

    schema = deepcopy(
        request_data["response_format"]["json_schema"]["schema"]
    )

    return {
        "systemInstruction": {
            "parts": system_parts
        },
        "contents": [{
            "role": "user",
            "parts": user_parts,
        }],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 8192,
            "thinkingConfig": {
                "thinkingLevel": "MINIMAL"
            },
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
        },
    }


def send_gemini_request(payload, *, timeout=120):
    """Send one Gemini request without automatic retries."""

    key = os.environ.get("GEMINI_API_KEY", "").strip()

    if not key:
        raise PermissionError("Gemini API key missing")

    request = urllib.request.Request(
        API_URL,
        data=json.dumps(
            payload,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8"),
        headers={
            "x-goog-api-key": key,
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(
            request, timeout=timeout
        ) as response:
            result = json.load(response)

    except urllib.error.HTTPError as exc:
        raise JudgeTransportError(
            f"Gemini HTTP failure: {exc.code}"
        ) from None

    except (urllib.error.URLError, TimeoutError):
        raise JudgeTransportError(
            "Gemini connection failure or timeout"
        ) from None

    if not isinstance(result, dict):
        raise JudgeTransportError("Invalid Gemini response")

    return result
