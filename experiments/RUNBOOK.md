# Runbook — development phase (both researchers)

One command per stage; expected outputs and success criteria inline. Never
commit or paste API keys. Raw outputs are immutable; results.jsonl is
append-only. The $1.50 stop-and-review cap is active.

## Phase 0 — Setup (done, re-runnable)

```powershell
cd C:\Users\tuana\Desktop\bitirme-tezi
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-contract.txt -r requirements-a.txt
.\.venv\Scripts\python.exe -m dataset.generate          # data + images + manifest + reports
.\.venv\Scripts\python.exe tests\a\test_dataset.py      # 23 tests
.\.venv\Scripts\python.exe tests\a\test_prompts.py      # 8 tests
.\.venv\Scripts\python.exe tests\a\test_reading_check.py  # 10 tests
.\.venv\Scripts\python.exe tests\a\test_runner.py       # 11 tests (mock, no key)
```

## Phase 1 — Joint clinical review (A + B, independent)

Open `dataset/clinical_review.md`; fill verdicts; adjudicate; record results.

## Phase 2 — Smoke test (A, needs own OpenRouter key)

```powershell
$env:OPENROUTER_API_KEY = "sk-or-..."                  # session-only
.\.venv\Scripts\python.exe -m experiments.runner --split development --smoke
```

- Expected: 8 calls (READING + D0 × 2 models × 2 modalities), ~30–60 s, ~$0.004.
- Success: outcomes mostly "ok"; no "auth_error".
- Outputs: `results/development/results.jsonl` + `results/development/raw/`.

## Phase 3 — Full development run (A)

```powershell
.\.venv\Scripts\python.exe -m experiments.runner --split development
```

- 448 logical requests, ~25–45 min (1 s delay); resume-safe: re-run continues
  unfinished keys only; valid unfavorable responses are never replaced.
- Interrupted? Just re-run the command.

## Phase 4 — Post-run verification (A produces, B consumes read-only)

```powershell
.\.venv\Scripts\python.exe -m experiments.reading_report --ground-truth dataset\ground_truth.jsonl --results results\development\results.jsonl
```

- Gate: ≥95% all-four per model overall AND per (model, modality, variant).
- Budget: inspect `results/development/budget_ledger.jsonl` (cumulative).
- B: run the joint integration test against `results/development/results.jsonl`.

## Phase 5 — Freeze before confirmatory (A + B, later)

Freeze N (20/40), models, prompts, seeds, scoring, analysis per DECISIONS.md;
then `python -m experiments.runner --split confirmatory`.
