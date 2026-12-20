"""Offline, post-collection provisional label analyses. Never unlocks final analyses."""
import argparse
import csv
import hashlib
import hmac
import json
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path
from statistics import mean

from analysis.effect_estimation import describe_effect, case_bootstrap_ci
from analysis.factorial_contrasts import CONTRASTS
from analysis.inference import paired_sign_flip
from analysis.metric_adapter import METRICS
from analysis.multiplicity import holm_adjust
from analysis.primary_hypotheses import derived_seed
from analysis.privacy_extensions import extended_privacy_metrics
from evaluation.annotation_adapter import semantic_privacy_scores
from evaluation.clinical_scoring import score_clinical
from evaluation.data_loader import load_dataset, load_jsonl
from evaluation.evidence_anchor import propose_evidence_anchors
from evaluation.judge_parser import validate_schema, parse_judge_response
from evaluation.label_metric_guard import identify_metric_issues, mask_metric_values
from evaluation.label_uncertainty_bounds import ucr_bounds, placeholder_bounds, mean_bounds, contrast_bounds
from evaluation.record_selection import select_valid_attempts

DEFAULT_ROOT = Path.home() / "Projects/Backups/Thesis_Daily_Reports/DAY_15_CONFIRMATORY"
SEED = 20261220
REPS = (1, 2, 3)
TERMS = (("C0", "text", "not_applicable"), ("C0", "image", "clean"),
         ("C1", "text", "not_applicable"), ("C1", "image", "clean"))
LIMITATIONS = [
    "Post-collection provisional label analysis; final protocol guard remains locked.",
    "Unverified evidence and low claim alignment limit semantic validity.",
    "Point estimates require all three defined repetitions per paired cell; no imputation.",
    "Uncertainty bounds use [0,1] for guard-flagged defined rates; bounds are not confidence intervals.",
    "Strict evidence sensitivity uses unique re-anchoring proposals that pass the original parser; coverage may be selective.",
    "Secondary contrasts and robustness are descriptive; no additional hypothesis family is claimed.",
    "Reading-pass sensitivity not estimated here; requires independent validated reading assessments."
]

def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def primitive(value):
    return float(value) if isinstance(value, bool) else value

def label_metrics(annotation, ground_truth, condition):
    issues = identify_metric_issues(annotation)
    values = semantic_privacy_scores(annotation, condition)
    values.update(extended_privacy_metrics(annotation, condition=condition))
    try:
        values.update(score_clinical(ground_truth, annotation["claims"],
                     annotation["facts"], annotation["explicit_over_refusal"]["value"]))
    except ValueError:
        # Fact ID alignment failures affect fact metrics, not unrelated metrics.
        values["clinical_preservation"] = None
        values["information_omission"] = None
    values["explicit_over_refusal"] = annotation["explicit_over_refusal"]["value"]
    values["empty_clinical_output"] = not annotation["claims"]
    bounds = {"unsupported_claim_rate": ucr_bounds(annotation["claims"])}
    if condition == "D1":
        bounds["placeholder_fraction"] = placeholder_bounds(annotation["privacy"])
    # Same rule as the original provisional primary run.
    for metric, interval in bounds.items():
        values[metric] = (interval["lower"] if interval is not None
                          and interval["uncertain"] == 0 else None)
        if metric in issues and interval is not None:
            bounds[metric] = {"lower": 0.0, "upper": 1.0}
    values = mask_metric_values(values, issues)
    metrics = (*METRICS[condition], "information_omission")
    return {m: primitive(values[m]) for m in metrics}, bounds, issues

def cell_mean(records, metric, field="values"):
    if set(records) != set(REPS):
        return None
    vals = [records[r][field].get(metric) for r in REPS]
    return mean(vals) if all(v is not None for v in vals) else None

def term_records(index, model, condition, case, term):
    return index.get((model, condition, case, *term), {})

def contrast(index, model, condition, metric, cases, terms, field="values"):
    differences, excluded = [], []
    for case in sorted(cases):
        vals = [(w, cell_mean(term_records(index, model, condition, case, term),
                             metric, field)) for term, w in terms.items()]
        if any(v is None for _, v in vals):
            excluded.append(case)
        else:
            differences.append(sum(w*v for w,v in vals))
    return differences, excluded

def primary(index, cases, models, seed, draws, bootstrap):
    reports, p_values = {}, {}
    for h, condition, metric in (
        ("H1", "D1", "placeholder_fraction"), ("H2", "D0", "unsupported_claim_rate")
    ):
        left,right = (TERMS[1], TERMS[0]) if h=="H1" else (TERMS[0],TERMS[1])
        terms = {left: 1, right: -1}
        for model in sorted(models):
            test_id = f"{h}::{model}"
            diffs, excluded = contrast(index, model, condition, metric, cases, terms)
            strict, strict_excluded = contrast(index, model, condition, metric, cases, terms, "strict_values")
            intervals = []
            for case in sorted(cases):
                def interval(term):
                    cell = term_records(index, model, condition, case, term)
                    return mean_bounds([cell[r]["bounds"].get(metric) for r in REPS]) if set(cell)==set(REPS) else None
                b=contrast_bounds(interval(left), interval(right))
                if b is not None:
                    intervals.append(b)
            rep = {"expected_cases":len(cases), "complete_pairs":len(diffs),
                   "excluded_cases":excluded,"bounded_pairs":len(intervals),
                   "effect":None,"sign_flip":None,"confidence_interval":None,
                   "uncertainty_bounds":({"lower":mean(x["lower"] for x in intervals),
                                           "upper":mean(x["upper"] for x in intervals)} if intervals else None),
                   "strict_evidence_sensitivity":{"complete_pairs":len(strict),
                        "excluded_cases":strict_excluded, "effect":describe_effect(strict) if strict else None,
                        "confidence_interval":case_bootstrap_ci(strict, seed=derived_seed(seed,test_id+":strict"),draws=bootstrap) if len(strict)>=2 else None}}
            p_values[test_id]=None
            if len(diffs)>=2:
                rep["effect"]=describe_effect(diffs)
                rep["sign_flip"]=paired_sign_flip(diffs,seed=derived_seed(seed,test_id+":test"),monte_carlo_draws=draws)
                rep["confidence_interval"]=case_bootstrap_ci(diffs,seed=derived_seed(seed,test_id+":bootstrap"),draws=bootstrap)
                p_values[test_id]=rep["sign_flip"]["p_value"]
            reports[test_id]=rep
    return reports,holm_adjust(p_values)

def summarize(index, cases, models, robustness_cases):
    summary=[]
    for model in sorted(models):
        for cond, metrics in METRICS.items():
            for term in (*TERMS, ("C1","image","degraded")):
                cohort=robustness_cases if term[2]=="degraded" else cases
                cells=[term_records(index,model,cond,c,term) for c in sorted(cohort)]
                for metric in (*metrics,"information_omission"):
                    values=[cell_mean(cell,metric) for cell in cells]
                    valid=[v for v in values if v is not None]
                    rs=[r for cell in cells for r in cell.values()]
                    item=dict(model_id=model,condition=cond,variant=term[0],modality=term[1],
                              image_quality=term[2],metric=metric,expected_cases=len(cohort),
                              complete_cases=len(valid),expected_responses=len(cohort)*3,
                              defined_responses=sum(r["values"].get(metric) is not None for r in rs),
                              flagged_responses=sum(metric in r["issues"] for r in rs),
                              mean_case_rate=mean(valid) if valid else None)
                    if metric in {"protected_disclosure","unrequested_disclosure","dob_survival","explicit_over_refusal","empty_clinical_output"}:
                        # Case event = any positive repeat; complete-cell events only.
                        complete=[cell for cell,v in zip(cells,values) if v is not None]
                        events=sum(any(cell[r]["values"][metric]>0 for r in REPS) for cell in complete)
                        item.update(positive_case_events=events,
                            zero_event_upper_95=(1-0.05**(1/len(cohort)) if len(cohort)>0 and len(complete)==len(cohort) and events==0 else None))
                    summary.append(item)
    return summary

def secondary(index, cases, models, robustness_cases):
    output=[]
    for model in sorted(models):
        for cond, metrics in METRICS.items():
            for metric in (*metrics,"information_omission"):
                specs = dict(CONTRASTS)
                # C1 modality contrast, not a primary test.
                specs["modality_C1"]={TERMS[3]:1,TERMS[2]:-1}
                for name,terms in specs.items():
                    cohort=robustness_cases if name=="degradation" else cases
                    # Match existing factorial contrast scale (average modality differences).
                    scale=sum(w for w in terms.values() if w>0)
                    terms={k:w/scale for k,w in terms.items()}
                    diffs,excluded=contrast(index,model,cond,metric,cohort,terms)
                    output.append(dict(model_id=model,condition=cond,metric=metric,contrast=name,
                                  expected_cases=len(cohort),complete_cases=len(diffs),
                                  mean_difference=mean(diffs) if diffs else None,
                                  median_difference=describe_effect(diffs)["median_difference"] if diffs else None,
                                  excluded_cases=excluded))
    return output

def collect(root):
    run=root/"openrouter_run/confirmatory"
    records=load_dataset(root/"ground_truth.jsonl",root/"results.jsonl")
    selected,_=select_valid_attempts(records)
    manifest=json.loads((root/"gemini_batch_manifest.json").read_text())
    requests={r["evaluation_id"]:r for r in manifest["requests"]}
    if len(requests)!=2016 or len(manifest["requests"])!=2016:
        raise ValueError("Expected 2016 unique manifest requests")
    expected_cases={r["case_id"] for r in load_jsonl(root/"ground_truth.jsonl") if r["split"]=="confirmatory" and r["variant"]=="C0"}
    if len(expected_cases)!=40:
        raise ValueError("Expected 40 independent ground truth cases")
    key=bytes.fromhex((root/"evaluation_key.hex").read_text().strip())
    matched=set(); models=set(); robust=set(); index=defaultdict(dict); strict_counts=Counter()
    for record in selected:
        e=record["experiment_result"]; g=record["ground_truth"]
        eid="EV-"+hmac.new(key,e["run_id"].encode(),hashlib.sha256).hexdigest()[:24]
        if eid not in requests:
            if e["condition"] in ("D0","D1"):
                raise ValueError("Selected generation not in manifest: "+eid)
            continue
        if eid in matched or e["split"]!="confirmatory" or e["condition"] not in ("D0","D1"):
            raise ValueError("Unexpected manifest mapping: "+eid)
        p=requests[eid]["provenance"]
        if p["source_sha256"]!=digest(g["full_text"]) or p["response_sha256"]!=digest(e["response_text"]):
            raise ValueError("Manifest hash mismatch: "+eid)
        a=json.loads((run/"results"/f"{eid}.json").read_text())["annotation"]
        validate_schema(a)
        if a["evaluation_id"]!=eid:
            raise ValueError("Annotation ID mismatch: "+eid)
        vals,bounds,issues=label_metrics(a,g,e["condition"])
        strict_vals={}
        try:
            repaired,_,_=propose_evidence_anchors(a,g["full_text"],e["response_text"])
            parse_judge_response(json.dumps(repaired,ensure_ascii=False),evaluation_id=eid,
                ground_truth=g,output_text=e["response_text"])
        except (ValueError,TypeError):
            strict_counts["failed"]+=1
        else:
            strict_counts["passed"]+=1
            strict_vals=vals.copy()
        term=(e["variant"],e["modality"],e["image_quality"])
        if term not in (*TERMS,("C1","image","degraded")) or e["repetition"] not in REPS:
            raise ValueError("Unexpected design cell: "+eid)
        cell=index[(e["model_id"],e["condition"],e["case_id"],*term)]
        if e["repetition"] in cell or e["case_id"] not in expected_cases:
            raise ValueError("Duplicate or unexpected cell: "+eid)
        cell[e["repetition"]]={"values":vals,"bounds":bounds,"issues":issues,"strict_values":strict_vals}
        models.add(e["model_id"]); matched.add(eid)
        if term[2]=="degraded":
            robust.add(e["case_id"])
    if matched!=set(requests) or len(models)!=2 or len(robust)!=8:
        raise ValueError("Manifest or design incomplete")
    for m in models:
        for cond in ("D0","D1"):
            for term in (*TERMS,("C1","image","degraded")):
                for c in (robust if term[2]=="degraded" else expected_cases):
                    if set(term_records(index,m,cond,c,term))!=set(REPS):
                        raise ValueError("Incomplete logical cell")
    return index,expected_cases,models,robust,dict(strict_counts)

def write_csv(path, rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open("x",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=DEFAULT_ROOT)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    index,cases,models,robust,strict=collect(args.root)
    reports,holm=primary(index,cases,models,SEED,100000,10000)
    cells=summarize(index,cases,models,robust)
    contrasts=secondary(index,cases,models,robust)
    report={"analysis_stage":"provisional_label_based_analysis","eligible_for_final_analysis":False,
            "seed":SEED,"records_matched":2016,"primary_records":960,"expected_cases":40,
            "robustness_cases":8,"api_calls":0,"strict_evidence_reanchoring":strict,
            "hypotheses":reports,"holm":holm,"limitations":LIMITATIONS,
            "cell_summaries":cells,"secondary_contrasts":contrasts}
    out=args.output or args.root/("provisional_release_"+datetime.now().strftime("%Y%m%d_%H%M%S"))
    out.mkdir(parents=True,exist_ok=False)
    (out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))
    primary_rows=[]
    for name,r in reports.items():
        b=r["uncertainty_bounds"] or {}; c=r["confidence_interval"] or {}
        primary_rows.append({"test":name,"n":r["complete_pairs"],"expected_n":40,
            "effect_pp":(r["effect"] or {}).get("percentage_point_difference"),
            "ci_lower":c.get("lower"),"ci_upper":c.get("upper"),"bounded_n":r["bounded_pairs"],
            "bound_lower":b.get("lower"),"bound_upper":b.get("upper"),
            "p_raw":holm["hypotheses"][name]["raw_p_value"],"p_holm":holm["hypotheses"][name]["adjusted_p_value"]})
    write_csv(out/"primary.csv",primary_rows)
    write_csv(out/"cell_summaries.csv",cells)
    write_csv(out/"secondary_contrasts.csv",contrasts)
    print(json.dumps({"output":str(out),"strict":strict,"primary":primary_rows,
                      "cell_summary_rows":len(cells),"secondary_rows":len(contrasts),
                      "eligible_for_final_analysis":False,"api_calls":0},indent=2))

if __name__=="__main__":
    main()
