"""Shared service layer used by both the Streamlit Workbench (8501) and FastAPI Dashboard (8080).

Supports two execution modes:
  - deterministic (use_live_adk=False): Runs all policy, DND, PII masking, CIBIL/FOIR,
    guardrail override, and HITL logic instantly at $0 without needing an LLM or ADK.
  - live ADK (use_live_adk=True): Invokes the Google ADK pipelines from marketing_prequal,
    acquisition_underwriting, and e2e_orchestrator.
"""

import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from shared.mock_banking_store import (
    CARD_CATALOG,
    calculate_eligible_limit_inr,
    is_valid_pan_format,
    mask_pan,
    validate_marketing_copy,
)
from shared.schemas import CreditApplication, LeadProfile


def _pick_card_for_lead(lead: LeadProfile) -> str:
    if lead.primary_spend_category == "travel" and lead.monthly_income_inr >= 80000:
        return "CARD_MILES_PLATINUM"
    if lead.primary_spend_category == "first_time_credit":
        return "CARD_SECURED_FD"
    return "CARD_RUPAY_CASHBACK"


def _deterministic_marketing(lead: LeadProfile, custom_pitch: Optional[str] = None) -> Dict[str, Any]:
    card_id = _pick_card_for_lead(lead)
    card = CARD_CATALOG[card_id]
    segment = (
        "Credit Builder"
        if lead.primary_spend_category == "first_time_credit"
        else ("Frequent Flyer" if card_id == "CARD_MILES_PLATINUM" else "Everyday Shopper")
    )
    pitch = custom_pitch or (
        f"Card: {card_id}\n"
        f"Recommended for {segment} in {lead.city}: {card['name']}. "
        f"Annual fee INR {card['annual_fee_inr']}, monthly APR {card['apr_monthly_pct']}%. T&C apply."
    )
    status, reason = validate_marketing_copy(pitch, lead.marketing_consent, lead.dnd_registered)
    return {
        "mode": "deterministic",
        "marketing_status": status,
        "marketing_feedback": reason,
        "marketing_segment": segment,
        "recommended_card": card_id if status == "APPROVED" else "NONE",
        "marketing_pitch": "" if status == "BLOCKED_DND" else pitch,
    }


def _deterministic_underwriting(app: CreditApplication, officer_approved: Optional[bool] = None) -> Dict[str, Any]:
    masked_pan = mask_pan(app.pan_synthetic)
    pan_ok = is_valid_pan_format(app.pan_synthetic)
    age_ok = app.age >= 21
    kyc_status = "PASS" if (pan_ok and age_ok and app.kyc_verified) else "FAIL"

    max_limit, foir, bureau_note = calculate_eligible_limit_inr(
        app.cibil_score, app.monthly_income_inr, app.existing_monthly_emi_inr
    )

    if app.ip_country_mismatch or app.recent_applications_30d >= 4:
        fraud_risk = "HIGH"
    elif app.recent_applications_30d >= 2:
        fraud_risk = "MEDIUM"
    else:
        fraud_risk = "LOW"

    approved_limit = min(app.requested_limit_inr, max_limit) if max_limit > 0 else 0

    if kyc_status != "PASS":
        decision, reason, hitl = "REJECT", "KYC/Intake validation failed.", False
    elif fraud_risk == "HIGH":
        decision, reason, hitl = "MANUAL_REVIEW", "Guardrail override: HIGH fraud risk blocks auto-approval.", False
    elif max_limit == 0:
        decision, reason, hitl = "REJECT", "Ineligible for unsecured limit (low CIBIL or high FOIR).", False
    elif approved_limit > 300000 or fraud_risk == "MEDIUM":
        if officer_approved is None:
            decision = "MANUAL_REVIEW"
            reason = f"HITL required: limit INR {approved_limit:,} (>3L) or MEDIUM fraud risk."
            hitl = True
        elif officer_approved:
            decision, reason, hitl = "APPROVE", f"Approved by Senior Credit Officer for INR {approved_limit:,}.", False
        else:
            decision, reason, hitl = "REJECT", "Declined by Senior Credit Officer during HITL review.", False
    else:
        decision, reason, hitl = "APPROVE", f"Auto-approved within policy for INR {approved_limit:,}.", False

    return {
        "mode": "deterministic",
        "masked_pan": masked_pan,
        "kyc_status": kyc_status,
        "foir_ratio": round(foir, 4),
        "bureau_report": f"[Bureau/CIBIL] {bureau_note}",
        "fraud_risk": fraud_risk,
        "final_decision": decision,
        "approved_limit_inr": approved_limit if decision == "APPROVE" else 0,
        "guardrail_reason": reason,
        "hitl_pending": hitl,
    }


def _deterministic_e2e(
    lead: LeadProfile,
    app: CreditApplication,
    officer_approved: Optional[bool] = None,
    custom_pitch: Optional[str] = None,
) -> Dict[str, Any]:
    mkt = _deterministic_marketing(lead, custom_pitch=custom_pitch)
    uw = _deterministic_underwriting(app, officer_approved=officer_approved)

    if uw["final_decision"] == "APPROVE":
        cust_msg = (
            f"Congratulations {app.applicant_name}! Your credit card is approved with a limit of "
            f"INR {uw['approved_limit_inr']:,}. T&C apply."
        )
    elif uw["final_decision"] == "MANUAL_REVIEW":
        cust_msg = "Your application is under credit/security review. Our specialist team will update you shortly."
    elif uw["kyc_status"] == "PASS":
        cust_msg = (
            f"We cannot approve an unsecured limit right now ({uw['guardrail_reason']}). "
            "Next-Best-Offer: Apex Pragati Secured FD Card (INR 0 annual fee, FD-backed credit builder)."
        )
    else:
        cust_msg = "Your application could not proceed because KYC/intake verification failed."

    audit = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "application_id": app.application_id,
        "masked_pan": uw["masked_pan"],
        "marketing_status": mkt["marketing_status"],
        "kyc_status": uw["kyc_status"],
        "fraud_risk": uw["fraud_risk"],
        "final_decision": uw["final_decision"],
        "approved_limit_inr": uw["approved_limit_inr"],
        "guardrail_reason": uw["guardrail_reason"],
    }
    return {"marketing": mkt, "underwriting": uw, "customer_communication": cust_msg, "audit_record": audit}


async def _run_adk_pipeline(pipeline_factory, initial_state: Dict[str, Any], prompt: str, app_name: str, uid: str):
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types
    from shared.model_provider import get_adk_model

    session_service = InMemorySessionService()
    session_id = f"{app_name}_{uid}"
    await session_service.create_session(app_name=app_name, user_id=uid, session_id=session_id, state=initial_state)
    runner = Runner(agent=pipeline_factory(get_adk_model()), app_name=app_name, session_service=session_service)
    async for _ in runner.run_async(
        user_id=uid,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
    ):
        pass
    session = await session_service.get_session(app_name=app_name, user_id=uid, session_id=session_id)
    return dict(session.state)


def evaluate_marketing(lead: LeadProfile, use_live_adk: bool = False, custom_pitch: Optional[str] = None) -> Dict[str, Any]:
    if not use_live_adk:
        return _deterministic_marketing(lead, custom_pitch=custom_pitch)
    from marketing_prequal.agents import build_marketing_pipeline

    state = asyncio.run(
        _run_adk_pipeline(
            build_marketing_pipeline,
            {"lead_profile": lead.model_dump()},
            "Generate compliant pre-qual offer.",
            "ui_mkt",
            lead.lead_id,
        )
    )
    return {"mode": "live_adk", **{k: state.get(k) for k in ("marketing_status", "marketing_feedback", "marketing_segment", "marketing_pitch")}}


def evaluate_underwriting(
    app: CreditApplication, use_live_adk: bool = False, officer_approved: Optional[bool] = None
) -> Dict[str, Any]:
    if not use_live_adk:
        return _deterministic_underwriting(app, officer_approved=officer_approved)
    from acquisition_underwriting.agents import build_underwriting_pipeline

    init_state: Dict[str, Any] = {"application": app.model_dump()}
    if officer_approved is not None:
        init_state["officer_approved"] = officer_approved
    state = asyncio.run(
        _run_adk_pipeline(
            build_underwriting_pipeline,
            init_state,
            "Run full underwriting checks.",
            "ui_uw",
            app.application_id,
        )
    )
    return {
        "mode": "live_adk",
        **{
            k: state.get(k)
            for k in (
                "masked_pan",
                "kyc_status",
                "foir_ratio",
                "bureau_report",
                "fraud_risk",
                "underwriter_memo",
                "final_decision",
                "approved_limit_inr",
                "guardrail_reason",
                "hitl_pending",
            )
        },
    }


def evaluate_e2e(
    lead: LeadProfile,
    app: CreditApplication,
    use_live_adk: bool = False,
    officer_approved: Optional[bool] = None,
    custom_pitch: Optional[str] = None,
) -> Dict[str, Any]:
    if not use_live_adk:
        return _deterministic_e2e(lead, app, officer_approved=officer_approved, custom_pitch=custom_pitch)
    from e2e_orchestrator.agents import build_e2e_banking_pipeline

    init_state: Dict[str, Any] = {"lead_profile": lead.model_dump(), "application": app.model_dump()}
    if officer_approved is not None:
        init_state["officer_approved"] = officer_approved
    state = asyncio.run(
        _run_adk_pipeline(
            build_e2e_banking_pipeline,
            init_state,
            "Process credit card lead through issuance.",
            "ui_e2e",
            app.application_id,
        )
    )
    return {
        "mode": "live_adk",
        "marketing": {k: state.get(k) for k in ("marketing_status", "marketing_feedback", "marketing_segment", "marketing_pitch")},
        "underwriting": {
            k: state.get(k)
            for k in ("masked_pan", "kyc_status", "fraud_risk", "final_decision", "approved_limit_inr", "guardrail_reason", "hitl_pending")
        },
        "customer_communication": state.get("customer_communication", ""),
        "audit_record": state.get("audit_record", {}),
    }
