"""Streamlit UI for the FinTech Credit & Policy Copilot (Local & Databricks App)."""

from __future__ import annotations

import streamlit as st

from src.agent import run_copilot
from src.config import CopilotConfig
from src.evaluate import run_evaluation
from src.local_store import SYNTHETIC_APPLICANTS

st.set_page_config(page_title="Credit & Policy Copilot", layout="wide")

cfg = CopilotConfig.from_env()
st.title("FinTech Credit & Policy Copilot")
st.caption(
    f"Mode: `{cfg.mode}` | LLM Provider: `{cfg.llm_provider}` | "
    "Educational Demo (100% synthetic data & mock rules)"
)

with st.sidebar:
    st.header("Underwriting Input")
    applicant_id = st.selectbox(
        "Applicant ID",
        options=sorted(SYNTHETIC_APPLICANTS.keys()),
        index=0,
    )
    question = st.text_area(
        "Underwriter Question",
        value="Evaluate credit eligibility, FOIR ratio, and cite applicable policy rules.",
        height=90,
    )
    run_btn = st.button("Run Copilot", type="primary", use_container_width=True)
    eval_btn = st.button("Run Golden Eval (4 Cases)", use_container_width=True)

if run_btn or "last_result" not in st.session_state:
    st.session_state["last_result"] = run_copilot(applicant_id, question, config=cfg)

res = st.session_state["last_result"]
app_data = res["applicant"]
foir_data = res["foir"]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Decision", res["decision"])
col2.metric("Recommended Limit", f"Rs.{res['recommended_limit_inr']:,.0f}")
col3.metric("Credit Score", app_data["credit_score"])
col4.metric("FOIR Ratio", f"{foir_data['foir_ratio']:.2%}", delta=foir_data["foir_band"])

left, right = st.columns([1.2, 1.0])
with left:
    st.subheader("Copilot Summary & Reasons")
    st.info(res["narrative"])
    for reason in res["reasons"]:
        st.write(f"- {reason}")

    st.subheader("Applicant Profile (UC Table / Local Store)")
    st.json(app_data)

with right:
    st.subheader("Cited Policy Chunks (Vector Search / Local RAG)")
    for hit in res["cited_policies"]:
        with st.expander(f"{hit['chunk_id']} — {hit['title']} (score={hit['score']})"):
            st.write(hit["chunk_text"])

    st.subheader("Execution Trace (MLflow / Local JSONL)")
    for idx, step in enumerate(res["trace_steps"], start=1):
        st.code(f"{idx}. {step}", language="text")

if eval_btn:
    st.divider()
    st.subheader("Golden-Dataset Evaluation Report")
    report = run_evaluation(cfg)
    st.write(f"Passed: **{report['passed']} / {report['total']}** (`{report['pass_rate']:.0%}`)")
    st.dataframe(report["results"], use_container_width=True)
