# Explicitly approved development-only pilot

Requires the quote-only transport patch and a prepared 16-record development
bundle. This is an operational test, not semantic validation or a final
confirmatory re-evaluation. It uses the prior judge model and provider,
temperature zero, and a pilot-specific 8192-token output cap. If current service
capability differs, it stops rather than falling back. No retry is performed.

Use a NEW dedicated OpenRouter API key with a lifetime credit limit of USD 0.25
(or less), no reset, and standard OpenRouter billing (not BYOK). Do not share
the key. The runner verifies the capped unused key with the key-info endpoint
before inference; it prompts for the secret without echoing. The provider cap
is the main spending control. The local code also stops on missing cost,
transport error, provider/model mismatch, or local budget exhaustion.
Actual billing should be checked in OpenRouter Activity. A timeout can leave
billing uncertain. Do not repeat the run automatically.

From the project root:

```sh
PYTHONPATH=. python tests/evaluation/test_quote_only_pilot_execution.py
PYTHONPATH=. python tools/run_quote_only_development_pilot.py --pilot /absolute/private/pilot/folder --approve-16-development-only-usd-025
```

Raw responses and the summary are stored privately in the pilot folder under
execution_once. Existing original records and reports are not changed. Never
commit the raw responses, private mapping, request bundle, or the API key.
The script refuses to rerun a bundle with an execution directory.

The resulting strict-pass count assesses structural/evidence consistency only.
A passing judge output may still be semantically wrong. No wider calls or final
analysis are authorized by this pilot.
