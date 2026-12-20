"""Local adjudication of candidate AI annotations. Not blinded human agreement."""
import hashlib
import json
import re
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from evaluation.judge_parser import parse_judge_response, validate_schema
from evaluation.label_metric_guard import identify_metric_issues

REVIEWERS={"researcher_a","researcher_b"}

def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def annotation_digest(annotation):
    return digest(json.dumps(annotation,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False))

def exact_matches(text,quote):
    if not isinstance(quote,str) or not quote.strip():
        return []
    matches=[]; pos=0
    while True:
        i=text.find(quote,pos)
        if i<0:
            return matches
        matches.append({"quote":quote,"start":i,"end":i+len(quote)})
        pos=i+1

def items(annotation):
    result={f"privacy.{k}":v for k,v in annotation["privacy"].items()}
    for group in ("claims","facts"):
        result.update({f"{group}.{i}":item for i,item in enumerate(annotation[group])})
    result["dob"]=annotation["dob"]
    result["explicit_over_refusal"]=annotation["explicit_over_refusal"]
    return result

def edit_evidence(annotation,item_id,field,operation,index,span,text):
    updated=deepcopy(annotation)
    item=items(updated)[item_id]
    if field not in ("output_evidence","source_evidence") or field not in item:
        raise ValueError("Unsupported evidence field")
    spans=item[field]
    if operation=="remove":
        if not 0<=index<len(spans):
            raise ValueError("Invalid evidence index")
        spans.pop(index)
    elif operation in ("append","replace"):
        if span is None or not 0<=span["start"]<span["end"]<=len(text) or text[span["start"]:span["end"]]!=span["quote"] or not span["quote"].strip():
            raise ValueError("Evidence must be an exact nonempty original-text span")
        if operation=="append":
            spans.append(deepcopy(span))
        else:
            if not 0<=index<len(spans):
                raise ValueError("Invalid evidence index")
            spans[index]=deepcopy(span)
    else:
        raise ValueError("Unknown evidence operation")
    return updated

def verify_binding(candidate,ground_truth,response,original_bytes):
    if digest(ground_truth["full_text"])!=candidate["source_sha256"]:
        raise ValueError("Source hash mismatch")
    if digest(response)!=candidate["response_sha256"]:
        raise ValueError("Response hash mismatch")
    if hashlib.sha256(original_bytes).hexdigest()!=candidate["original_file_sha256"]:
        raise ValueError("Original judge file hash mismatch")
    original=json.loads(original_bytes)["annotation"]
    if original["evaluation_id"]!=candidate["evaluation_id"]:
        raise ValueError("Original evaluation ID mismatch")
    if candidate["annotation"]["evaluation_id"]!=candidate["evaluation_id"]:
        raise ValueError("Candidate evaluation ID mismatch")
    return original

def save_review(out,reviewer,eid,annotation,candidate,ground_truth,response,reason,status,attested):
    if reviewer not in REVIEWERS or not re.fullmatch(r"EV-[0-9a-f]{24}",eid):
        raise ValueError("Invalid review identity")
    if candidate["evaluation_id"]!=eid or annotation.get("evaluation_id")!=eid:
        raise ValueError("Annotation evaluation ID mismatch")
    if status not in ("draft","approved","blocked"):
        raise ValueError("Unknown review status")
    if not isinstance(reason,str) or not reason.strip():
        raise ValueError("Reviewer rationale required")
    if digest(ground_truth["full_text"])!=candidate["source_sha256"] or digest(response)!=candidate["response_sha256"]:
        raise ValueError("Input binding mismatch")
    if status=="approved":
        if not attested:
            raise ValueError("Reviewer confirmation required")
        parse_judge_response(json.dumps(annotation,ensure_ascii=False),evaluation_id=eid,
                             ground_truth=ground_truth,output_text=response)
        if identify_metric_issues(annotation):
            raise ValueError("Unresolved metric guard issues")
    else:
        validate_schema(annotation)
    record={"reviewer_id":reviewer,"evaluation_id":eid,"review_status":status,
      "review_type":"ai_candidate_adjudication_not_independent_annotation",
      "timestamp_utc":datetime.now(timezone.utc).isoformat(),
      "reason":reason,"reviewer_attested":bool(attested),
      "original_file_sha256":candidate["original_file_sha256"],
      "source_sha256":candidate["source_sha256"],"response_sha256":candidate["response_sha256"],
      "candidate_annotation_sha256":annotation_digest(candidate["annotation"]),
      "reviewed_annotation_sha256":annotation_digest(annotation),
      "reviewed_annotation":annotation,"eligible_for_final_analysis":False}
    target=Path(out)/reviewer/eid
    target.mkdir(parents=True,exist_ok=True,mode=0o700)
    path=target/(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")+"_"+uuid4().hex[:8]+".json")
    with path.open("x",encoding="utf-8") as f:
        json.dump(record,f,ensure_ascii=False,indent=2,allow_nan=False)
    return path

def latest_review(out,reviewer,eid):
    files=sorted((Path(out)/reviewer/eid).glob("*.json"))
    return json.loads(files[-1].read_text()) if files else None
