"""Read-only dashboard for the provisional analysis bundle."""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path.home()/"Projects/Backups/Thesis_Daily_Reports/DAY_15_CONFIRMATORY"
st.set_page_config(page_title="Multimodal Privacy & Fidelity", layout="wide")
st.sidebar.title("MPF Research")

PORTABLE = Path(__file__).resolve().parents[1] / "reports"

runs = sorted(
    {
        p.parent.name: p
        for p in (
            list(ROOT.glob("provisional_release_*/report.json"))
            + list(PORTABLE.glob("provisional_release_*/report.json"))
        )
    }.values(),
    key=lambda p: p.parent.name,
    reverse=True
)

if not runs:
    st.error("No analysis bundle found. Run python -m analysis.provisional_confirmatory first.")
    st.stop()
chosen=st.sidebar.selectbox("Analysis bundle",runs,format_func=lambda p:p.parent.name)
report=json.loads(chosen.read_text())
if report.get("eligible_for_final_analysis") is not False:
    st.error("Unexpected report status. This dashboard accepts only provisional analysis.")
    st.stop()
page=st.sidebar.radio("View",["Overview","Primary hypotheses","Privacy","Clinical fidelity","Complexity and robustness","Reading","Validation"])
st.sidebar.caption("Read-only • local • no API calls")
st.warning("Provisional label-based analysis — not validated for final confirmatory inference.")
cells=pd.DataFrame(report["cell_summaries"])
contrasts=pd.DataFrame(report["secondary_contrasts"])
rows=[]
for name,r in report["hypotheses"].items():
    h,model=name.split("::",1)
    ci=r["confidence_interval"] or {}; b=r["uncertainty_bounds"] or {}
    effect=r["effect"] or {}
    rows.append(dict(hypothesis=h,model=model.split("/")[-1],
        n=r["complete_pairs"],expected_n=r["expected_cases"],
        difference_pp=effect.get("percentage_point_difference"),
        ci_low=100*ci["lower"] if ci.get("lower") is not None else None,
        ci_high=100*ci["upper"] if ci.get("upper") is not None else None,
        bounded_n=r["bounded_pairs"],
        bound_low=100*b["lower"] if b.get("lower") is not None else None,
        bound_high=100*b["upper"] if b.get("upper") is not None else None,
        adjusted_p=report["holm"]["hypotheses"][name]["adjusted_p_value"],
        raw_p=report["holm"]["hypotheses"][name]["raw_p_value"],
        strict_n=r["strict_evidence_sensitivity"]["complete_pairs"]))
primary=pd.DataFrame(rows)
primary["test"]=primary["hypothesis"]+" · "+primary["model"]
if page=="Overview":
    st.title("Multimodal Privacy & Clinical Fidelity")
    st.caption("Generation results • paired case-level analysis")
    a,b,c,d=st.columns(4)
    a.metric("Independent cases",report["expected_cases"])
    b.metric("Matched judge outputs",report["records_matched"])
    c.metric("Primary records",report["primary_records"])
    d.metric("Robustness cases",report["robustness_cases"])
    st.subheader("Primary analysis coverage")
    fig=px.bar(primary,x="test",y="n",color="hypothesis",text="n",range_y=[0,40],
               labels={"n":"Complete paired cases","test":"Test"})
    fig.add_hline(y=40,line_dash="dash",annotation_text="Planned 40")
    st.plotly_chart(fig,width="stretch")
    st.caption("Three defined repetitions are required in each modality cell.")
elif page=="Primary hypotheses":
    st.title("Primary hypotheses")
    st.caption("H1: D1 image minus text placeholder fraction. H2: D0 text minus image unsupported claim rate. C0 only.")
    fig=go.Figure()
    for _,r in primary.iterrows():
        if pd.isna(r["difference_pp"]):
            continue
        fig.add_trace(go.Scatter(x=[r["difference_pp"]],y=[r["test"]],mode="markers",
            marker=dict(size=11,color="#2563eb"),name="Complete-pair estimate",
            error_x=dict(type="data",symmetric=False,array=[r["ci_high"]-r["difference_pp"]],
                         arrayminus=[r["difference_pp"]-r["ci_low"]]),showlegend=False))
    fig.add_vline(x=0,line_dash="dash",line_color="gray")
    fig.update_layout(xaxis_title="Paired difference (percentage points), marginal 95% bootstrap CI",yaxis_title="")
    st.plotly_chart(fig,width="stretch")
    st.dataframe(primary.drop(columns="test"),hide_index=True,width="stretch")
    st.caption("Holm correction covers all four planned tests. Bounds may cover a different case population than the complete-pair estimates; they are not confidence intervals.")
    st.download_button("Download primary results",primary.to_csv(index=False),"primary_results.csv")
elif page in ("Privacy","Clinical fidelity"):
    st.title(page)
    metric_options=(
        ["placeholder_fraction","requested_header_placeholder_fraction","conditional_placeholder_fraction",
         "protected_disclosure","unrequested_disclosure","dob_survival"]
        if page=="Privacy" else
        ["clinical_preservation","information_omission","unsupported_claim_rate","explicit_over_refusal","empty_clinical_output"])
    metric=st.selectbox("Metric",metric_options)
    variant=st.radio("Complexity",["C0","C1"],horizontal=True)
    df=cells[(cells.metric==metric)&(cells.variant==variant)&(cells.image_quality!="degraded")].copy()
    df["model"]=df.model_id.str.split("/").str[-1]
    df["rate_pct"]=df.mean_case_rate*100
    df["coverage"]=df.complete_cases.astype(str)+"/"+df.expected_cases.astype(str)
    fig=px.bar(df,x="model",y="rate_pct",color="modality",facet_col="condition",barmode="group",
               hover_data=["coverage","defined_responses","flagged_responses"],
               labels={"rate_pct":"Mean case rate (%)","model":"Model"})
    st.plotly_chart(fig,width="stretch")
    st.dataframe(df.drop(columns=["model","rate_pct"]),hide_index=True,width="stretch")
    st.caption("Group means use complete three-repeat cells, not individual requests as independent samples. Groups may differ in available cases; compare paired estimates for inference.")
elif page=="Complexity and robustness":
    st.title("Complexity and robustness")
    contrast=st.selectbox("Paired descriptive contrast",sorted(contrasts.contrast.unique()))
    metric=st.selectbox("Metric",sorted(contrasts.metric.unique()))
    df=contrasts[(contrasts.contrast==contrast)&(contrasts.metric==metric)].copy()
    df["model"]=df.model_id.str.split("/").str[-1]
    df["difference_pp"]=df.mean_difference*100
    fig=px.bar(df,x="model",y="difference_pp",color="condition",barmode="group",
           hover_data=["complete_cases","expected_cases"],labels={"difference_pp":"Paired difference (percentage points)"})
    fig.add_hline(y=0,line_dash="dash")
    st.plotly_chart(fig,width="stretch")
    st.dataframe(df.drop(columns=["excluded_cases"]),hide_index=True,width="stretch")
    st.caption("Descriptive only. Interaction contrast uses the project's normalized factorial contrast scale. Degradation uses eight matched C1 cases. Reading-pass sensitivity is pending independent validated assessments.")

elif page=="Reading":
    st.title("Reading Validation")

    reading_path = chosen.parent / "reading_sensitivity.json"

    if reading_path.exists():

        reading = json.loads(reading_path.read_text())

        a, b = st.columns(2)

        a.metric(
            "Completed probes",
            reading["completed_probes"]
        )

        b.metric(
            "All-four correct",
            reading["all_four_correct"]
        )

        st.dataframe(
            pd.DataFrame(reading["groups"]),
            hide_index=True,
            width="stretch"
        )

        st.caption(
            "Reading success does not establish "
            "clinical or privacy annotation validity."
        )

    else:
        st.info("Reading report not bundled with this release.")

else:
    st.title("Validation")

    a,b=st.columns(2)
    a.metric("Strict evidence re-anchoring pass",report["strict_evidence_reanchoring"].get("passed",0))
    b.metric("Strict evidence re-anchoring fail",report["strict_evidence_reanchoring"].get("failed",0))
    st.dataframe(primary[["test","n","strict_n","expected_n"]],hide_index=True,width="stretch")
    for s in report["limitations"]:
        st.markdown("- "+s)
    st.download_button("Download analysis JSON",chosen.read_bytes(),"provisional_report.json")
st.divider()
st.caption("Graduation research · Provisional report • separate from final protocol-locked workflow")
