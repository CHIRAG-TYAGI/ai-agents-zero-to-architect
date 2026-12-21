"""Offline synthetic store, governed-tool simulators, and deterministic policy rules.

Keeps 100% parity with sql/01_setup_unity_catalog.sql so you can develop and test
locally at $0 before connecting to Databricks Free Edition.
"""

from __future__ import annotations

import math
import re
from typing import Any

SYNTHETIC_APPLICANTS: dict[str, dict[str, Any]] = {
    "APP-1001": {
        "applicant_id": "APP-1001",
        "full_name": "Aarav Mehta",
        "city": "Bengaluru",
        "employment_type": "SALARIED",
        "monthly_income_inr": 120000.0,
        "existing_monthly_emi_inr": 18000.0,
        "requested_limit_inr": 300000.0,
        "credit_score": 778,
        "kyc_status": "VERIFIED",
        "account_tenure_months": 42,
        "application_notes": "Clean repayment history across 3 years; primary salary account active.",
        "ai_risk_tag": "LOW_RISK",
    },
    "APP-1002": {
        "applicant_id": "APP-1002",
        "full_name": "Priya Sharma",
        "city": "Pune",
        "employment_type": "SELF_EMPLOYED",
        "monthly_income_inr": 95000.0,
        "existing_monthly_emi_inr": 22000.0,
        "requested_limit_inr": 250000.0,
        "credit_score": 742,
        "kyc_status": "PENDING_VIDEO_KYC",
        "account_tenure_months": 18,
        "application_notes": "Good bureau score but video KYC address proof still pending verification.",
        "ai_risk_tag": "KYC_HOLD",
    },
    "APP-1003": {
        "applicant_id": "APP-1003",
        "full_name": "Rohan Verma",
        "city": "Delhi",
        "employment_type": "SALARIED",
        "monthly_income_inr": 65000.0,
        "existing_monthly_emi_inr": 31000.0,
        "requested_limit_inr": 200000.0,
        "credit_score": 628,
        "kyc_status": "VERIFIED",
        "account_tenure_months": 9,
        "application_notes": "High existing EMI load and recent unsecured inquiry spike.",
        "ai_risk_tag": "HIGH_LEVERAGE",
    },
    "APP-1004": {
        "applicant_id": "APP-1004",
        "full_name": "Neha Kulkarni",
        "city": "Mumbai",
        "employment_type": "SALARIED",
        "monthly_income_inr": 180000.0,
        "existing_monthly_emi_inr": 35000.0,
        "requested_limit_inr": 450000.0,
        "credit_score": 705,
        "kyc_status": "VERIFIED",
        "account_tenure_months": 24,
        "application_notes": "Stable income; moderate credit score in 650-719 band requesting high limit.",
        "ai_risk_tag": "MODERATE_SCORE",
    },
}

POLICY_CHUNKS: list[dict[str, str]] = [
    {
        "chunk_id": "POL-01",
        "policy_section": "KYC_GATE",
        "title": "Mandatory KYC Verification Gate",
        "chunk_text": (
            "Rule POL-01: Every applicant must have kyc_status equal to VERIFIED before "
            "automated approval. Any PENDING or MISMATCH status forces MANUAL_REVIEW regardless of credit score."
        ),
    },
    {
        "chunk_id": "POL-02",
        "policy_section": "FOIR_LIMIT",
        "title": "Fixed Obligation to Income Ratio (FOIR) Thresholds",
        "chunk_text": (
            "Rule POL-02: FOIR = (existing_monthly_emi + estimated_new_emi) / monthly_income, "
            "where estimated_new_emi is 5% of requested_limit. FOIR > 0.55 triggers REJECT. "
            "FOIR between 0.45 and 0.55 triggers MANUAL_REVIEW. FOIR <= 0.45 is eligible."
        ),
    },
    {
        "chunk_id": "POL-03",
        "policy_section": "SCORE_TIERS",
        "title": "Credit Score Underwriting Bands",
        "chunk_text": (
            "Rule POL-03: Credit score < 650 results in REJECT. Credit score between 650 and 719 "
            "requires MANUAL_REVIEW with starter cap <= 1.5x monthly income. Credit score >= 720 "
            "qualifies for auto-approval up to 3x monthly income if KYC and FOIR pass."
        ),
    },
    {
        "chunk_id": "POL-04",
        "policy_section": "TENURE_BONUS",
        "title": "Account Tenure & Limit Multiplier",
        "chunk_text": (
            "Rule POL-04: Salaried applicants with tenure >= 24 months and score >= 750 qualify "
            "for standard 3x monthly income credit limit. Self-employed applicants require >= 12 months "
            "tenure for standard approval."
        ),
    },
]

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def get_applicant_risk_profile(applicant_id: str) -> dict[str, Any]:
    """Local mirror of UC Function get_applicant_risk_profile(p_applicant_id)."""
    normalized = applicant_id.strip().upper()
    if normalized not in SYNTHETIC_APPLICANTS:
        available = ", ".join(sorted(SYNTHETIC_APPLICANTS))
        raise KeyError(f"Applicant {applicant_id!r} not found. Try one of: {available}")
    return dict(SYNTHETIC_APPLICANTS[normalized])


def calculate_foir_eligibility(
    monthly_income_inr: float,
    existing_monthly_emi_inr: float,
    requested_limit_inr: float,
) -> dict[str, Any]:
    """Local mirror of UC Function calculate_foir_eligibility."""
    if monthly_income_inr <= 0:
        raise ValueError("monthly_income_inr must be positive")

    estimated_new_emi = round(requested_limit_inr * 0.05, 2)
    total_emi = round(existing_monthly_emi_inr + estimated_new_emi, 2)
    foir_ratio = round(total_emi / monthly_income_inr, 4)

    if foir_ratio > 0.55:
        foir_band = "EXCEEDS_CAP_REJECT"
    elif foir_ratio > 0.45:
        foir_band = "BORDERLINE_MANUAL_REVIEW"
    else:
        foir_band = "ELIGIBLE"

    return {
        "estimated_new_emi": estimated_new_emi,
        "total_emi": total_emi,
        "foir_ratio": foir_ratio,
        "foir_band": foir_band,
        "max_standard_limit": round(monthly_income_inr * 3.0, 2),
    }


def rank_policy_chunks(
    chunks: list[dict[str, Any]], query: str, top_k: int = 3, source: str | None = None
) -> list[dict[str, Any]]:
    """Rank policy chunks using pure-Python TF-IDF keyword scoring."""
    query_tokens = _tokenize(query)
    if not query_tokens:
        out = [dict(c, score=1.0) for c in chunks[:top_k]]
        if source:
            for item in out:
                item["source"] = source
        return out

    doc_tokens_list = [
        _tokenize(f"{c['title']} {c['policy_section']} {c['chunk_text']}") for c in chunks
    ]
    total_docs = len(chunks)

    scored: list[tuple[float, dict[str, Any]]] = []
    for chunk, doc_tokens in zip(chunks, doc_tokens_list):
        if not doc_tokens:
            continue
        score = 0.0
        for term in set(query_tokens):
            tf = doc_tokens.count(term)
            if tf == 0:
                continue
            df = sum(1 for dt in doc_tokens_list if term in dt)
            idf = math.log((total_docs + 1) / (df + 0.5)) + 1.0
            score += (1.0 + math.log(tf)) * idf
        item = dict(chunk, score=round(score, 4))
        if source:
            item["source"] = source
        scored.append((item["score"], item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored[:top_k]]


def search_credit_policy(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Pure-Python TF-IDF style keyword retriever mirroring Mosaic AI Vector Search."""
    return rank_policy_chunks(POLICY_CHUNKS, query, top_k=top_k)


def evaluate_underwriting_decision(
    applicant: dict[str, Any], foir: dict[str, Any]
) -> dict[str, Any]:
    """Deterministic underwriting rule engine shared across local & Databricks modes."""
    reasons: list[str] = []
    score = int(applicant["credit_score"])
    kyc_status = str(applicant["kyc_status"])
    income = float(applicant["monthly_income_inr"])
    requested_limit = float(applicant["requested_limit_inr"])
    foir_ratio = float(foir["foir_ratio"])
    max_standard_limit = float(foir["max_standard_limit"])

    if score < 650:
        reasons.append(f"POL-03: Credit score {score} is below minimum threshold (650).")
    if foir_ratio > 0.55:
        reasons.append(f"POL-02: FOIR {foir_ratio:.2%} exceeds maximum cap (55%).")

    if reasons:
        return {
            "decision": "REJECT",
            "recommended_limit_inr": 0.0,
            "reasons": reasons,
        }

    review_reasons: list[str] = []
    recommended_limit = min(requested_limit, max_standard_limit)

    if kyc_status != "VERIFIED":
        review_reasons.append(f"POL-01: KYC status is {kyc_status!r}; VERIFIED required.")
    if 0.45 < foir_ratio <= 0.55:
        review_reasons.append(f"POL-02: FOIR {foir_ratio:.2%} is in borderline band (45%-55%).")
    if 650 <= score < 720:
        starter_cap = round(income * 1.5, 2)
        recommended_limit = min(recommended_limit, starter_cap)
        review_reasons.append(
            f"POL-03: Credit score {score} is in 650-719 band; starter cap Rs.{starter_cap:,.0f} requires review."
        )
    if requested_limit > max_standard_limit:
        review_reasons.append(
            f"POL-03/04: Requested limit Rs.{requested_limit:,.0f} exceeds 3x income cap (Rs.{max_standard_limit:,.0f})."
        )

    if review_reasons:
        return {
            "decision": "MANUAL_REVIEW",
            "recommended_limit_inr": round(recommended_limit, 2),
            "reasons": review_reasons,
        }

    return {
        "decision": "APPROVE",
        "recommended_limit_inr": round(recommended_limit, 2),
        "reasons": [
            f"POL-01: KYC verified.",
            f"POL-02: FOIR {foir_ratio:.2%} within 45% eligibility cap.",
            f"POL-03/04: Credit score {score} >= 720 qualifies for up to 3x monthly income.",
        ],
    }
