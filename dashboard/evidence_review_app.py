"""Local AI candidate adjudication workspace; never changes original annotations."""
import hashlib
import hmac
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from evaluation.data_loader import load_dataset
from evaluation.record_selection import select_valid_attempts
from evaluation.human_candidate_review import (
    annotation_digest, edit_evidence, exact_matches, items,
    latest_review, save_review, verify_binding
)
from evaluation.judge_parser import parse_judge_response
from evaluation.label_metric_guard import identify_metric_issues

ROOT=Path.home()/"Projects/Backups/Thesis_Daily_Reports/DAY_15_CONFIRMATORY"
st.set_page_config(page_title="MPF Evidence Review",layout="wide")
st.title("Evidence adjudication")
st.warning("Human review of AI candidates; not independent blinded annotation or final protocol approval.")
st.sidebar.caption("Local only · append-only reviews · no API calls")
runs=sorted(ROOT.glob("context_review_*/summary.json"),reverse=True)
if not runs:
    st.error("Run tools/audit_context_candidates.py first.")
    st.stop()
run=st.sidebar.selectbox("Candidate run",runs,format_func=lambda p:p.parent.name).parent
review_root=run/"human_reviews"
reviewer=st.sidebar.radio("Reviewer ID (self-reported)",["researcher_a","researcher_b"])

@st.cache_data(show_spinner="Loading candidate index…")
def load_candidates(path):
    def read(name):
        with (Path(path)/name).open() as f:
            return {r["evaluation_id"]:r for r in map(json.loads,f)}
    return read("candidates.jsonl"),read("review_queue.jsonl")

@st.cache_data(show_spinner="Binding source and generated texts…")
def load_records(root):
    root=Path(root)
    records=load_dataset(root/"ground_truth.jsonl",root/"results.jsonl")
    selected,_=select_valid_attempts(records)
    key=bytes.fromhex((root/"evaluation_key.hex").read_text().strip())
    mapping={}
    for r in selected:
        e=r["experiment_result"]
        if e["condition"] not in ("D0","D1"):
            continue
        eid="EV-"+hmac.new(key,e["run_id"].encode(),hashlib.sha256).hexdigest()[:24]
        if eid in mapping:
            raise ValueError("Duplicate evaluation ID")
        mapping[eid]=r
    return mapping

candidates,queue=load_candidates(str(run))
summary=json.loads((run/"summary.json").read_text())
statuses={}
review_dir=review_root/reviewer
if review_dir.exists():
    for folder in review_dir.iterdir():
        if folder.is_dir():
            previous=latest_review(review_root,reviewer,folder.name)
            if previous:
                statuses[folder.name]=previous["review_status"]

a,b,c,d=st.columns(4)
a.metric("Candidate records",len(candidates))
b.metric("Strict failures",summary["audit"].get("remaining_fail",0))
c.metric("Queued records",len(queue))
d.metric("Your approved reviews",sum(v=="approved" for v in statuses.values()))
scope=st.sidebar.radio("Review priority",["Label guard issues","Strict failures","Context changes","Review queue","All records"])
status=st.sidebar.selectbox("Status",["Not approved","All","Approved","Blocked"])
def included(eid):
    q=queue.get(eid,{})
    match=(
        bool(q.get("metric_issues")) if scope=="Label guard issues" else
        not candidates[eid]["strict_pass"] if scope=="Strict failures" else
        bool(q.get("context_edits")) if scope=="Context changes" else
        eid in queue if scope=="Review queue" else True
    )
    done=statuses.get(eid)
    return match and (status=="All" or (status=="Not approved" and done!="approved") or
                      (status=="Approved" and done=="approved") or (status=="Blocked" and done=="blocked"))
choices=[eid for eid in sorted(candidates) if included(eid)]
st.sidebar.caption(f"{len(choices)} records match current filters")
if not choices:
    st.info("No records for the selected filters.")
    st.stop()
eid=st.sidebar.selectbox("Evaluation ID",choices)
candidate=candidates[eid]; q=queue.get(eid,{})
record=load_records(str(ROOT))[eid]
g=record["ground_truth"]; e=record["experiment_result"]
source=g["full_text"]; response=e["response_text"]
original_path=ROOT/"openrouter_run/confirmatory/results"/f"{eid}.json"
original=verify_binding(candidate,g,response,original_path.read_bytes())
if e["run_id"]!=candidate["source_run_id"]:
    st.error("Source run ID mismatch")
    st.stop()
st.subheader(eid)
st.caption(f"{g['document_type']} · Reviewer {reviewer} · Prior status: {statuses.get(eid,'unreviewed')}")
st.write("Candidate strict result:", "PASS" if candidate["strict_pass"] else "FAIL")
if q.get("first_strict_error"):
    st.error(q["first_strict_error"])

left,right=st.columns(2)
with left:
    st.markdown("**Canonical source**")
    st.text_area("Source text",source,height=330,disabled=True,key=f"source:{eid}")
with right:
    st.markdown("**Generated response**")
    st.text_area("Response text",response,height=330,disabled=True,key=f"response:{eid}")

with st.expander("Additional context/formatting proposals",expanded=bool(q.get("context_edits"))):
    for edit in q.get("context_edits",[]):
        st.markdown(f"**{edit['path']} — {edit['method']}**")
        st.code(json.dumps({"before":edit["before"],"after":edit["after"]},ensure_ascii=False,indent=2),language="json")
    if not q.get("context_edits"):
        st.caption("No additional context changes.")
with st.expander("Unresolved evidence and metric guard issues",expanded=bool(q.get("first_strict_error") or q.get("metric_issues"))):
    st.json({"unresolved_evidence":q.get("unresolved_evidence",[]),"metric_issues":q.get("metric_issues",{})})
with st.expander("Original AI annotation (unchanged)"):
    st.json(original)

prefix=f"{run.name}:{reviewer}:{eid}"
editor_key=prefix+":editor"
if editor_key not in st.session_state:
    last=latest_review(review_root,reviewer,eid)
    initial=last["reviewed_annotation"] if last else candidate["annotation"]
    if last and last["candidate_annotation_sha256"]!=annotation_digest(candidate["annotation"]):
        st.error("Saved review refers to a different candidate version.")
        st.stop()
    st.session_state[editor_key]=json.dumps(initial,ensure_ascii=False,indent=2)

st.subheader("Review and correct")
try:
    current=json.loads(st.session_state[editor_key])
    selectable=items(current)
except (ValueError,KeyError,TypeError):
    selectable={}
    st.warning("Correct the annotation JSON below before using the evidence helper.")

if selectable:
    item_id=st.selectbox("Annotation item",list(selectable),key=prefix+":item")
    item=selectable[item_id]
    st.json(item)
    fields=[k for k in ("output_evidence","source_evidence") if k in item]
    if fields:
        field=st.radio("Evidence target",fields,horizontal=True,key=prefix+":"+item_id+":field")
        text=source if field=="source_evidence" else response
        choices_ops=["append"]+(["replace","remove"] if item[field] else [])
        op=st.radio("Evidence action",choices_ops,horizontal=True,key=prefix+":"+item_id+":"+field+":op")
        evidence_idx=0
        if op!="append":
            evidence_idx=st.selectbox("Evidence index",range(len(item[field])),key=prefix+":"+item_id+":"+field+":idx")
        span=None
        if op!="remove":
            query=st.text_area("Paste the exact quotation from the source or response",key=prefix+":"+item_id+":"+field+":quote")
            matches=exact_matches(text,query)
            st.caption(f"{len(matches)} exact occurrence(s)")
            if matches:
                selected_index=st.selectbox("Select the intended occurrence",range(len(matches)),
                    format_func=lambda i:f"{matches[i]['start']}:{matches[i]['end']} · "+text[max(0,matches[i]['start']-25):min(len(text),matches[i]['end']+25)].replace("\n"," "),
                    key=prefix+":"+item_id+":"+field+":match",index=0 if len(matches)==1 else None)
                span=matches[selected_index] if selected_index is not None else None
        if st.button("Apply evidence change",disabled=(op!="remove" and span is None),key=prefix+":apply"):
            updated=edit_evidence(current,item_id,field,op,evidence_idx,span,text)
            st.session_state[editor_key]=json.dumps(updated,ensure_ascii=False,indent=2)
            st.rerun()
    st.caption("For semantic corrections, edit the selected item's label, flags, or rationale in the JSON below. Never change IDs to force a match.")

annotation_text=st.text_area("Editable candidate annotation (JSON)",height=500,key=editor_key)
reason=st.text_area("Review rationale / changes made",key=prefix+":reason")
attested=st.checkbox("I manually checked the source and response, all proposed evidence changes and all semantic labels for this record.",key=prefix+":attestation")
columns=st.columns(3)
draft=columns[0].button("Save draft",key=prefix+":draft")
check=columns[1].button("Check strict validation",key=prefix+":check")
approve=columns[2].button("Approve record",key=prefix+":approve",disabled=not attested)
block=st.button("Mark blocked / requires further review",key=prefix+":blocked")
if draft or check or approve or block:
    try:
        edited=json.loads(annotation_text)
        if check or approve:
            parse_judge_response(json.dumps(edited,ensure_ascii=False),evaluation_id=eid,ground_truth=g,output_text=response)
            st.success("Structural and exact-evidence validation passed.")
            issues=identify_metric_issues(edited)
            if issues:
                st.json(issues)
                if approve:
                    raise ValueError("Resolve metric guard issues before approval.")
        if draft or approve or block:
            path=save_review(review_root,reviewer,eid,edited,candidate,g,response,reason,
                "approved" if approve else "blocked" if block else "draft",attested)
            st.success(f"Saved append-only review: {path.name}")
            st.caption("Navigate to the next evaluation ID to refresh progress.")
    except (ValueError,TypeError,KeyError) as exc:
        st.error(str(exc))
st.divider()
st.caption("Review files remain in the local backup directory. Do not commit them to GitHub. No final analysis is unlocked.")
