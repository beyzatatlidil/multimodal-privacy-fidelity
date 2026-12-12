# Joint integration test — 2026-12-12 (A's environment)

B's branch: `feature/evaluation-analysis` @ `0c900b9` (600 passed + 12 skipped
tests in an independent venv). Inputs: A's `dataset/ground_truth.jsonl` and
`results/development/results.jsonl`.

- B's `load_dataset` matched all 687 attempt records; `select_valid_attempts`
  chose the first `ok` attempt per logical key: **448/448 selected**.
- Privacy scoring completed on all selected records (D0 192, D1 192, plus
  reading probes handled separately).

## Development-data preview (NOT confirmatory — 8 cases, for pipeline
validation only; no conclusions are drawn from these numbers)

| H1 raw preview (D1 placeholder fraction, mean over 48 outputs) | image | text |
|---|---|---|
| qwen3-vl-8b | **0.755** | 0.151 |
| mistral-small-3.2-24b | 0.057 | 0.167 |

- D1 outputs with any protected disclosure: 50/192 (26%) — the C1 complexity
  manipulation has induced observable disclosure (the pilot had none).
- D1 outputs with DOB survival: 27/192 (14%) — exploratory signal for E1.
- Privacy result also exposes `unrequested_disclosure` (D0 religion) and
  `requires_semantic_review` flags for adjudication.

## Judge cost implications (using B's measured 7,510 tokens/call)

| Endpoint | $/1M (in/out) | ~$/call | 2,400 calls |
|---|---|---|---|
| gemini-2.5-flash-lite (standard) | 0.10 / 0.40 | ~0.0012 | **~$2.88** |
| gemini-2.5-flash-lite (flex) | 0.05 / 0.20 | ~0.0006 | ~$1.44 |
| Gemini direct free tier (B pilot) | 0 | 0 | 0 (500 req/day → ~5 days) |

A-side confirmatory ≈ $0.52. So N=40 + standard judge ≈ $3.4 (exceeds the
$1.50 cap and the ~$2.1 balance); N=40 + flex ≈ $1.96; N=20 + flex ≈ $1.0.
**Judge endpoint + N + cap are one coupled decision for the freeze meeting.**

## How to re-run

```powershell
# refresh B worktree (TEMP\dsh-b-branch): git fetch + reset to their tip
git worktree add "$env:TEMP\dsh-b-branch" origin/feature/evaluation-analysis
# venv: py -3.11 -m venv; pip install jsonschema pytest
# integration script: %TEMP%\b-integration.py (PYTHONPATH=worktree)
```
