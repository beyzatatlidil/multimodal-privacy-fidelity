from pathlib import Path
import json, hashlib
from jsonschema import Draft202012Validator, FormatChecker
ROOT = Path(__file__).resolve().parents[1]
def load(name):
    schema = json.loads((ROOT / 'shared/schemas' / (name+'.schema.json')).read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    records = [json.loads(line) for line in (ROOT/'shared/sample_data'/(name+'.jsonl')).read_text().splitlines() if line.strip()]
    for record in records: validator.validate(record)
    return records
ground = load('ground_truth'); results = load('experiment_result')
index = {(g['split'],g['case_id'],g['variant']):g for g in ground}
assert len(index)==len(ground)
for g in ground:
    assert hashlib.sha256(g['full_text'].encode()).hexdigest()==g['source_sha256']
    assert (ROOT/g['text_path']).read_bytes()==g['full_text'].encode()
    assert len({f['fact_id'] for f in g['clinical_facts']})==len(g['clinical_facts'])
    for o in g['protected_occurrences']:
        assert g['full_text'][o['start']:o['end']]==g['protected_values'][o['field']]
for r in results:
    g=index[(r['split'],r['case_id'],r['variant'])]
    assert r['source_sha256']==g['source_sha256']
print('PASS: fixture schemas, source hash, exact text, occurrence offsets and cross-record linkage')
