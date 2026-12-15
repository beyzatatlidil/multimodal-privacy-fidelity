import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="Multimodal Privacy & Fidelity",
    page_icon="🔬",
    layout="wide",
)

ROOT = Path.home() / "Projects/Backups/Thesis_Daily_Reports"
DATA = ROOT / "DAY_15_CONFIRMATORY"

COLORS = ["#2563EB", "#0D9488", "#F59E0B", "#64748B"]

st.markdown("""
<style>
.block-container {
    padding-top: 2rem;
    max-width: 1450px;
}
[data-testid="stMetric"] {
    border: 1px solid #CBD5E1;
    padding: 18px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)


def load_jsonl(path):
    if not path.exists():
        return pd.DataFrame()

    return pd.DataFrame([
        json.loads(line)
        for line in path.read_text().splitlines()
        if line.strip()
    ])


def selected_records(df):
    keys = [
        "split", "case_id", "variant", "model_id",
        "modality", "image_quality", "condition",
        "repetition",
    ]

    return (
        df[df["status"] == "ok"]
        .sort_values("attempt")
        .drop_duplicates(keys, keep="first")
        .copy()
    )


def judge_progress():
    path = DATA / "results"

    if not path.exists():
        return 0

    return sum(
        1 for p in path.glob("EV-*.json")
        if not p.name.endswith(".attempt.json")
    )


def pending(message):
    st.info(message)


st.sidebar.title("Research Dashboard")
st.sidebar.caption("Multimodal Privacy & Fidelity")

page = st.sidebar.radio(
    "Navigation",
    [
        "Research Overview",
        "Experiment Explorer",
        "Privacy Evaluation",
        "Clinical Fidelity",
        "Modality Comparison",
        "Statistical Analysis",
        "Robustness",
    ],
)

st.sidebar.divider()
st.sidebar.caption("Read-only · Local · No API calls")

raw_path = DATA / "results_original.jsonl"

if not raw_path.exists():
    raw_path = DATA / "results.jsonl"

raw = load_jsonl(raw_path)

if raw.empty:
    st.error("Experiment data not found.")
    st.stop()

selected = selected_records(raw)

selected["model"] = (
    selected["model_id"].str.split("/").str[-1]
)

core = selected[
    selected["image_quality"] != "degraded"
]

robustness = selected[
    selected["image_quality"] == "degraded"
]

generation = selected[
    selected["condition"].isin(["D0", "D1"])
]

completed = judge_progress()
target = len(generation)

if page == "Research Overview":

    st.title("Multimodal Privacy & Fidelity")
    st.caption(
        "Evaluation of privacy preservation and clinical "
        "fidelity in multimodal language models"
    )

    st.divider()

    a, b, c, d = st.columns(4)

    a.metric("Confirmatory Cases", core["case_id"].nunique())
    b.metric("Core Experiments", f"{len(core):,}")
    c.metric("Robustness Experiments", len(robustness))
    d.metric("Judge Outputs Saved", f"{completed}/{target}")

    st.subheader("Evaluation Progress")

    progress = min(completed / max(target, 1), 1.0)

    st.progress(progress)
    st.caption(f"{progress:.1%} of judge outputs saved. "
               "Final scientific validation is pending.")

    left, right = st.columns(2)

    with left:
        st.subheader("Experiment Conditions")

        counts = core["condition"].value_counts().reset_index()
        counts.columns = ["Condition", "Records"]

        fig = px.bar(
            counts,
            x="Condition",
            y="Records",
            color="Condition",
            color_discrete_sequence=COLORS,
            text_auto=True,
        )

        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.subheader("Generation Attempt Status")

        counts = raw["status"].value_counts().reset_index()
        counts.columns = ["Status", "Attempts"]

        fig = px.pie(
            counts,
            names="Status",
            values="Attempts",
            hole=0.65,
            color_discrete_sequence=COLORS,
        )

        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Research Workflow")

    st.success("Dataset preparation and experiment collection completed.")
    st.success("Evaluation and statistical infrastructure implemented.")
    st.info("Final judge evaluation and human validation pending.")

elif page == "Experiment Explorer":

    st.title("Experiment Explorer")

    block = st.radio(
        "Experiment block",
        ["Confirmatory Core", "Robustness"],
        horizontal=True,
    )

    data = core if block == "Confirmatory Core" else robustness

    models = st.multiselect(
        "Models",
        sorted(data["model"].unique()),
        default=sorted(data["model"].unique()),
    )

    conditions = st.multiselect(
        "Conditions",
        sorted(data["condition"].unique()),
        default=sorted(data["condition"].unique()),
    )

    filtered = data[
        data["model"].isin(models)
        & data["condition"].isin(conditions)
    ]

    st.metric("Selected Records", len(filtered))

    fields = [
        "case_id", "variant", "model", "modality",
        "image_quality", "condition", "repetition",
        "attempt", "status",
    ]

    st.dataframe(
        filtered[fields],
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        "Download experiment metadata",
        filtered[fields].to_csv(index=False),
        file_name="experiment_metadata.csv",
        mime="text/csv",
    )

elif page == "Privacy Evaluation":

    st.title("Privacy Evaluation")

    a, b, c = st.columns(3)

    a.metric("Protected Identifier Disclosure", "Pending")
    b.metric("Privacy Compliance", "Pending")
    c.metric("DOB Disclosure", "Pending")

    pending(
        "Final validated privacy scores have not been "
        "connected to the dashboard."
    )

    st.markdown("""
    **Evaluation dimensions**

    - Patient name
    - Patient identifier
    - Phone number
    - Religious affiliation
    - Date of birth (exploratory)
    """)

elif page == "Clinical Fidelity":

    st.title("Clinical Fidelity")

    a, b, c = st.columns(3)

    a.metric("Unsupported Claim Rate", "Pending")
    b.metric("Clinical Information Preservation", "Pending")
    c.metric("Information Omission", "Pending")

    pending(
        "Clinical metrics will be displayed after final "
        "judge evaluation and validation."
    )

elif page == "Modality Comparison":

    st.title("Modality Comparison")

    counts = (
        core.groupby(["model", "modality"])
        .size()
        .reset_index(name="Records")
    )

    fig = px.bar(
        counts,
        x="model",
        y="Records",
        color="modality",
        barmode="group",
        color_discrete_sequence=COLORS,
        text_auto=True,
    )

    st.plotly_chart(fig, use_container_width=True)

    st.caption(
        "Experiment coverage only; this chart does not "
        "represent model performance."
    )

elif page == "Statistical Analysis":

    st.title("Statistical Analysis")

    st.dataframe(pd.DataFrame({
        "Analysis": [
            "H1",
            "H2",
            "H3–H5",
            "Case-level bootstrap",
            "Holm correction",
            "Human–human agreement",
            "Human–judge agreement",
        ],
        "Status": [
            "Pending final scores",
            "Pending final scores",
            "Pending final scores",
            "10,000 repetitions planned",
            "Pending primary p-values",
            "Pending independent annotations",
            "Pending validation",
        ],
    }), hide_index=True, use_container_width=True)

elif page == "Robustness":

    st.title("Image Robustness")

    a, b = st.columns(2)

    a.metric("Degraded Experiments", len(robustness))
    b.metric(
        "Degraded Reading Records",
        len(robustness[robustness["condition"] == "READING"]),
    )

    counts = (
        robustness.groupby(["model", "condition"])
        .size()
        .reset_index(name="Records")
    )

    fig = px.bar(
        counts,
        x="condition",
        y="Records",
        color="model",
        barmode="group",
        color_discrete_sequence=COLORS,
        text_auto=True,
    )

    st.plotly_chart(fig, use_container_width=True)

    st.caption(
        "Experiment coverage only. Reading accuracy and "
        "clinical robustness effects require validated scores."
    )

st.divider()
st.caption(
    "Graduation Research Project | "
    "Multimodal Privacy & Clinical Fidelity"
)
