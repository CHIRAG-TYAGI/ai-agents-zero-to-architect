"""Server 2: Streamlit Banking Test Workbench (Port 8501).

Run:
  cd 02-google-adk/capstone-banking-credit-card
  streamlit run ui/streamlit_app/app.py --server.port 8501
"""

import sys
from pathlib import Path

import streamlit as st

CAPSTONE_ROOT = Path(__file__).resolve().parents[2]
if str(CAPSTONE_ROOT) not in sys.path:
    sys.path.insert(0, str(CAPSTONE_ROOT))

from shared.schemas import CreditApplication, LeadProfile
from ui.service import evaluate_e2e, evaluate_marketing, evaluate_underwriting

st.set_page_config(page_title="Banking Credit Card ADK Workbench", layout="wide")
st.title("Apex Bank — Credit Card Acquisition & Marketing Workbench")
st.caption("Synthetic Demo Only | Supports Deterministic Rule Mode ($0) & Live Google ADK Mode")

use_live_adk = st.sidebar.toggle("Use Live Google ADK + LLM", value=False)
st.sidebar.info("Turn ON when `google-adk` + Ollama/Gemini env vars are configured. OFF runs deterministic policy engine.")

tab_mkt, tab_uw, tab_e2e = st.tabs(["1. Marketing & DND", "2. Underwriting & HITL", "3. E2E Funnel & Audit"])

with tab_mkt:
    col1, col2 = st.columns(2)
    with col1:
        lead_id = st.text_input("Lead ID", "LEAD-101")
        city = st.text_input("City", "Bengaluru")
        income_mkt = st.number_input("Monthly Income (INR)", min_value=10000, value=120000, step=5000, key="mkt_inc")
        spend = st.selectbox("Primary Spend", ["travel", "groceries_upi", "dining_online", "first_time_credit"])
    with col2:
        consent = st.checkbox("Marketing Consent Opt-In", value=True)
        dnd = st.checkbox("DND Registered", value=False)
        custom_pitch = st.text_area("Optional Custom Copy (test banned phrases / missing T&C)", value="")

    if st.button("Run Marketing Pre-Qual", type="primary"):
        lead = LeadProfile(
            lead_id=lead_id,
            city=city,
            monthly_income_inr=int(income_mkt),
            primary_spend_category=spend,
            marketing_consent=consent,
            dnd_registered=dnd,
        )
        res = evaluate_marketing(lead, use_live_adk=use_live_adk, custom_pitch=custom_pitch or None)
        st.json(res)

with tab_uw:
    c1, c2, c3 = st.columns(3)
    with c1:
        app_id = st.text_input("Application ID", "APP-101")
        name = st.text_input("Applicant Name", "Rohan Verma")
        pan = st.text_input("Synthetic PAN", "ABCDE1234F")
        age = st.number_input("Age", min_value=18, max_value=80, value=32)
    with c2:
        emp = st.selectbox("Employment", ["salaried", "self_employed"])
        income_uw = st.number_input("Monthly Income (INR)", min_value=10000, value=160000, step=5000, key="uw_inc")
        emi = st.number_input("Existing Monthly EMI (INR)", min_value=0, value=20000, step=2000)
        req_limit = st.number_input("Requested Limit (INR)", min_value=10000, value=450000, step=25000)
    with c3:
        cibil = st.slider("CIBIL Score", min_value=300, max_value=900, value=790)
        kyc_ok = st.checkbox("KYC Verified", value=True)
        ip_mismatch = st.checkbox("IP Country Mismatch (Fraud Flag)", value=False)
        vel = st.number_input("Applications in Last 30d", min_value=1, max_value=10, value=1)

    officer_choice = st.radio("Credit Officer HITL Decision (if triggered)", ["Pending", "Approve", "Reject"], horizontal=True)
    officer_map = {"Pending": None, "Approve": True, "Reject": False}

    if st.button("Run Underwriting Engine", type="primary"):
        app_obj = CreditApplication(
            application_id=app_id,
            applicant_name=name,
            pan_synthetic=pan,
            age=int(age),
            employment_type=emp,
            monthly_income_inr=int(income_uw),
            existing_monthly_emi_inr=int(emi),
            requested_card_id="CARD_MILES_PLATINUM",
            requested_limit_inr=int(req_limit),
            kyc_verified=kyc_ok,
            cibil_score=int(cibil),
            ip_country_mismatch=ip_mismatch,
            recent_applications_30d=int(vel),
        )
        res = evaluate_underwriting(app_obj, use_live_adk=use_live_adk, officer_approved=officer_map[officer_choice])
        if res.get("hitl_pending"):
            st.warning(res.get("guardrail_reason"))
        elif res.get("final_decision") == "APPROVE":
            st.success(f"APPROVED: INR {res.get('approved_limit_inr', 0):,}")
        else:
            st.error(f"{res.get('final_decision')}: {res.get('guardrail_reason')}")
        st.json(res)

with tab_e2e:
    st.write("Runs full funnel using the Lead + Application inputs from Tabs 1 & 2.")
    if st.button("Run Full E2E Funnel", type="primary"):
        lead = LeadProfile(
            lead_id=lead_id,
            city=city,
            monthly_income_inr=int(income_mkt),
            primary_spend_category=spend,
            marketing_consent=consent,
            dnd_registered=dnd,
        )
        app_obj = CreditApplication(
            application_id=app_id,
            applicant_name=name,
            pan_synthetic=pan,
            age=int(age),
            employment_type=emp,
            monthly_income_inr=int(income_uw),
            existing_monthly_emi_inr=int(emi),
            requested_card_id="CARD_MILES_PLATINUM",
            requested_limit_inr=int(req_limit),
            kyc_verified=kyc_ok,
            cibil_score=int(cibil),
            ip_country_mismatch=ip_mismatch,
            recent_applications_30d=int(vel),
        )
        res = evaluate_e2e(
            lead,
            app_obj,
            use_live_adk=use_live_adk,
            officer_approved=officer_map[officer_choice],
            custom_pitch=custom_pitch or None,
        )
        st.subheader("Customer Communication")
        st.info(res.get("customer_communication", ""))
        st.subheader("Masked Audit Trail & Full Output")
        st.json(res)
