# Confirmatory freeze checklist (fill at the joint freeze meeting)

Per DECISIONS.md final gate and V2 §14. Record every value, the date, and both
researchers' sign-off in the decision log; then commit and note the commit hash.
Nothing below may change after collection starts.

| # | Item | Value to record |
|---|---|---|
| 1 | N | 40 (target) or 20 (fallback) |
| 2 | Models | exact OpenRouter slugs + version snapshots |
| 3 | Provider policy | M1 Parasail; M2 DeepInfra (pinned, no fallback) — countersigned |
| 4 | Prompts | 6 frozen SHA-256s (prompt_audit.md) + document-type mapping |
| 5 | Decoding | temperature 0; READING 100 / D0-D1 800 tokens |
| 6 | Repetitions | K=3, independent requests; READING rep 1 |
| 7 | Case set | 40 confirmatory case IDs + SHA-256s of canonical texts |
| 8 | Renderer | 900×1200 canvas, Consolas 20, wrap 64, margins 36/28 — render_manifest.json |
| 9 | Degradation preset | downsample 2x + Gaussian blur 1.2 (dataset/degrade.py) — approved? |
| 10 | Budget | measured dev costs, agreed cap, contingency, who tops up |
| 11 | Scoring | B's codebook + judge config commit hash |
| 12 | Analysis | H1-H5/E1/E2 contrasts, Holm family, bootstrap seed — frozen |
| 13 | Clinical review | joint sign-off on all 48 cases (form filled) |
| 14 | Supervisor/ethics | any required approvals + thesis deadline |
| 15 | Seed | randomization seed for task ordering/interleaving |

## Freeze record

- Date: ___
- A: ___ / B: ___ / supervisor (if any): ___
- Frozen commit hash: ___
- Deviations (if any): ___

After freeze: run `python -m experiments.runner --split confirmatory --allow-confirmatory`.
