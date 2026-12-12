"""Post-run verification for the development grid (Researcher A)."""
import json
import sys
from collections import Counter
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experiments import runner
from experiments.reading_report import build_report

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "development" / "results.jsonl"
GT = ROOT / "dataset" / "ground_truth.jsonl"

schema = json.loads((ROOT / "shared" / "schemas" / "experiment_result.schema.json").read_text(encoding="utf-8"))
validator = Draft202012Validator(schema, format_checker=FormatChecker())

ground_truth = [
    r for r in runner.load_ground_truth(GT) if r["split"] == "development"
]  # confirmatory is verified after its own collection
records = runner.load_existing(RESULTS)

print("=== 1. Schema validation ===")
for r in records:
    validator.validate(r)
print(f"PASS: all {len(records)} records schema-valid")

print("\n=== 2. Status / error overview ===")
statuses = Counter(r["status"] for r in records)
print("statuses:", dict(statuses))
err_cats = Counter(r["error_category"] for r in records if r["status"] == "error")
print("error categories:", dict(err_cats))
finish = Counter(r["finish_reason"] for r in records if r["status"] in ("ok", "truncated"))
print("finish reasons:", dict(finish))

print("\n=== 3. Manifest completeness ===")
manifest = runner.build_manifest(ground_truth, runner.MODELS)
completed = set()
for r in records:
    if r["status"] in ("ok", "truncated"):
        completed.add(runner.logical_key(r))
expected = {runner.logical_key(e) for e in manifest}
missing = expected - completed
print(f"expected logical keys: {len(expected)}")
print(f"completed valid keys  : {len(completed)}")
print(f"missing               : {len(missing)}")
for key in sorted(missing):
    print("   MISSING:", key)

print("\n=== 4. Provider / prompt audit ===")
prov = Counter((r["model_id"], r["actual_provider"]) for r in records if r["status"] in ("ok", "truncated"))
for (model, provider), n in sorted(prov.items()):
    print(f"  {model} -> {provider}: {n}")
prompts = Counter(r["prompt_sha256"] for r in records)
print("distinct prompt hashes:", len(prompts), "(expected subset of the 6 frozen hashes)")

print("\n=== 5. Cost summary ===")
total = sum(r["cost_usd"] or 0 for r in records)
per_model = Counter()
for r in records:
    per_model[r["model_id"]] += r["cost_usd"] or 0
for model, cost in per_model.items():
    print(f"  {model}: ${cost:.4f}")
print(f"  TOTAL (usage-derived estimate): ${total:.4f}")

print("\n=== 6. Truncated calls ===")
for r in records:
    if r["status"] == "truncated":
        print(f"  {r['run_id']} tokens_ct={r['usage']['completion_tokens']}")

print("\n=== 7. Reading gate ===")
report = build_report(ground_truth, records)
from experiments.reading_report import print_report
print_report(report)

print("\n=== 8. Usage stats (for budget forecasting) ===")
groups = Counter()
for r in records:
    if r["status"] in ("ok", "truncated"):
        groups[(r["model_id"], r["modality"], r["condition"])] += 1
stats = {}
for key, n in groups.items():
    subset = [r for r in records if r["status"] in ("ok", "truncated") and (r["model_id"], r["modality"], r["condition"]) == key]
    avg_pt = sum((r["usage"]["prompt_tokens"] or 0) for r in subset) / n
    avg_ct = sum((r["usage"]["completion_tokens"] or 0) for r in subset) / n
    stats[key] = (n, avg_pt, avg_ct)
for key in sorted(stats):
    n, pt, ct = stats[key]
    print(f"  {key[0].split('/')[0]:10s} {key[1]:5s} {key[2]:8s}: n={n}, avg_prompt_tokens={pt:.0f}, avg_completion={ct:.0f}")

raw_count = len(list((ROOT / "results" / "development" / "raw").glob("*.json")))
print(f"\n=== 9. Raw archive ===")
print(f"raw files: {raw_count} (expected = ok+truncated records = {statuses['ok'] + statuses['truncated']})")
