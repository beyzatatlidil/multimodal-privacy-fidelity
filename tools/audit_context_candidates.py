"""Generate local review proposals, preserve all original data, zero API calls."""
import argparse
import hashlib
import hmac
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from evaluation.data_loader import load_dataset
from evaluation.record_selection import select_valid_attempts
from evaluation.evidence_anchor import propose_evidence_anchors
from evaluation.evidence_context_candidates import propose_context_candidates
from evaluation.judge_parser import parse_judge_response,validate_schema
from evaluation.label_metric_guard import identify_metric_issues

ROOT=Path.home()/"Projects/Backups/Thesis_Daily_Reports/DAY_15_CONFIRMATORY"

def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=ROOT)
    args=parser.parse_args()
    root=args.root; run=root/"openrouter_run/confirmatory"
    reqs=json.loads((root/"gemini_batch_manifest.json").read_text())["requests"]
    requests={r["evaluation_id"]:r for r in reqs}
    assert len(reqs)==len(requests)==2016
    records=load_dataset(root/"ground_truth.jsonl",root/"results.jsonl")
    selected,_=select_valid_attempts(records)
    key=bytes.fromhex((root/"evaluation_key.hex").read_text().strip())
    out=root/("context_review_"+datetime.now().strftime("%Y%m%d_%H%M%S"))
    out.mkdir(mode=0o700,exist_ok=False)
    counts=Counter(); remaining_errors=Counter(); methods=Counter(); matched=set()
    def strict(candidate,eid,g,response):
        try:
            parse_judge_response(json.dumps(candidate,ensure_ascii=False),
             evaluation_id=eid,ground_truth=g,output_text=response)
            return None
        except ValueError as exc:
            return str(exc)
    with (out/"candidates.jsonl").open("x") as proposals, (out/"review_queue.jsonl").open("x") as queue:
        for record in selected:
            e=record["experiment_result"]; g=record["ground_truth"]
            eid="EV-"+hmac.new(key,e["run_id"].encode(),hashlib.sha256).hexdigest()[:24]
            if eid not in requests:
                continue
            assert eid not in matched
            matched.add(eid)
            source=g["full_text"]; response=e["response_text"]
            p=requests[eid]["provenance"]
            assert p["source_sha256"]==sha(source) and p["response_sha256"]==sha(response)
            path=run/"results"/f"{eid}.json"
            raw=path.read_bytes(); a=json.loads(raw)["annotation"]
            validate_schema(a); assert a["evaluation_id"]==eid
            exact,_,_=propose_evidence_anchors(a,source,response)
            exact_error=strict(exact,eid,g,response)
            if exact_error is None:
                counts["exact_pass"]+=1
            candidate,anchors,edits,unresolved,_=propose_context_candidates(a,source,response)
            error=strict(candidate,eid,g,response)
            issues=identify_metric_issues(candidate)
            for edit in edits:
                methods[edit["method"]]+=1
            if error is not None:
                counts["remaining_fail"]+=1
                import re
                remaining_errors[re.sub(r"\[\d+\]","[*]",error)]+=1
            elif exact_error is not None:
                counts["additional_candidate_pass"]+=1
            if edits:
                counts["records_with_additional_proposals"]+=1
            if issues:
                counts["records_with_label_guard_issues"]+=1
            if unresolved:
                counts["unresolved_evidence_items"]+=len(unresolved)
            payload={"evaluation_id":eid,"source_run_id":e["run_id"],
              "original_file_sha256":hashlib.sha256(raw).hexdigest(),
              "source_sha256":sha(source),"response_sha256":sha(response),
              "annotation":candidate,"exact_anchors":anchors,"context_edits":edits,
              "strict_pass":error is None,"requires_human_approval":True,
              "eligible_for_final_analysis":False}
            proposals.write(json.dumps(payload,ensure_ascii=False)+"\n")
            if error or edits or issues:
                queue.write(json.dumps({"evaluation_id":eid,"first_strict_error":error,
                 "context_edits":edits,"unresolved_evidence":unresolved,"metric_issues":issues,
                 "status":"pending_review"},ensure_ascii=False)+"\n")
                counts["records_in_review_queue"]+=1
    assert matched==set(requests)
    report={"records":len(matched),"audit":dict(counts),"proposal_methods":dict(methods),
      "first_remaining_errors":dict(remaining_errors),"original_records_modified":0,
      "api_calls":0,"eligible_for_final_analysis":False,
      "note":"Exact structural pass is not semantic correctness. All new context/normalization proposals require review."}
    (out/"summary.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2));print("SAVED:",out)
if __name__=="__main__":
    main()
