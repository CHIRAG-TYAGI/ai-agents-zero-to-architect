"""Synthetic India-banking catalog, deterministic compliance rules, and mock scenarios."""

import re
from typing import Tuple

PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")

CARD_CATALOG = {
    "CARD_RUPAY_CASHBACK": {
        "name": "Apex RuPay Everyday Cashback",
        "annual_fee_inr": 499,
        "apr_monthly_pct": 3.49,
        "min_cibil": 700,
        "min_income_inr": 25000,
        "best_for": "groceries_upi, dining_online",
    },
    "CARD_MILES_PLATINUM": {
        "name": "Apex Horizon Travel Platinum",
        "annual_fee_inr": 2999,
        "apr_monthly_pct": 3.25,
        "min_cibil": 750,
        "min_income_inr": 80000,
        "best_for": "travel",
    },
    "CARD_SECURED_FD": {
        "name": "Apex Pragati Secured FD Card",
        "annual_fee_inr": 0,
        "apr_monthly_pct": 2.99,
        "min_cibil": 0,
        "min_income_inr": 10000,
        "best_for": "first_time_credit / credit_builder",
    },
}

BANNED_MARKETING_PHRASES = (
    "guaranteed approval",
    "100% approved",
    "zero risk",
    "free money",
    "no credit check",
)


def mask_pan(pan: str) -> str:
    """Mask synthetic PAN so raw identifier never enters LLM context or audit logs."""
    cleaned = (pan or "").strip().upper()
    if len(cleaned) != 10:
        return "INVALID_PAN"
    return f"XXXXX{cleaned[5:]}"


def is_valid_pan_format(pan: str) -> bool:
    return bool(PAN_REGEX.match((pan or "").strip().upper()))


def validate_marketing_copy(copy_text: str, marketing_consent: bool, dnd_registered: bool) -> Tuple[str, str]:
    """Deterministic TRAI/RBI-inspired marketing consent & copy compliance check."""
    if dnd_registered or not marketing_consent:
        return "BLOCKED_DND", "Outbound marketing blocked: customer is on DND or lacks opt-in consent."

    lowered = (copy_text or "").lower()
    for phrase in BANNED_MARKETING_PHRASES:
        if phrase in lowered:
            return "NEEDS_REVISION", f"Prohibited claim detected: '{phrase}'. Remove absolute approval promises."

    has_disclosure = any(tok in lowered for tok in ("fee", "apr", "t&c", "terms"))
    if not has_disclosure:
        return "NEEDS_REVISION", "Missing mandatory fee/APR/T&C disclosure reference."

    return "APPROVED", "Compliant marketing pitch (consent verified, no banned claims, disclosure included)."


def calculate_eligible_limit_inr(cibil_score: int, monthly_income_inr: int, existing_emi_inr: int) -> Tuple[int, float, str]:
    """Deterministic credit limit & FOIR calculation in INR."""
    foir = existing_emi_inr / max(monthly_income_inr, 1)
    if cibil_score < 650:
        return 0, foir, f"CIBIL {cibil_score} below unsecured minimum (650); FOIR={foir:.0%}."

    if foir > 0.55:
        return 0, foir, f"FOIR {foir:.0%} exceeds 55% ceiling; high existing debt burden."

    if cibil_score >= 750:
        raw_limit = monthly_income_inr * 3
        band = "PRIME (750+)"
    else:
        raw_limit = min(monthly_income_inr * 2, 200000)
        band = "NEAR_PRIME (650-749)"

    # Reduce limit proportionally if FOIR is elevated (40%-55%)
    if foir > 0.40:
        raw_limit = int(raw_limit * 0.6)

    rounded_limit = max(25000, (raw_limit // 5000) * 5000)
    return rounded_limit, foir, f"Band={band}, FOIR={foir:.0%}, MaxEligibleLimit=INR {rounded_limit:,}."
