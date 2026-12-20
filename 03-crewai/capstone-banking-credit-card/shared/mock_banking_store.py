"""Deterministic India-banking catalog, DND/copy rules, PII masking, and CIBIL/FOIR math."""

import re
from typing import Tuple

PAN_REGEX = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")

CARD_CATALOG = {
    "CARD_RUPAY_CASHBACK": {"name": "Apex RuPay Everyday Cashback", "annual_fee_inr": 499, "apr_monthly_pct": 3.49},
    "CARD_MILES_PLATINUM": {"name": "Apex Horizon Travel Platinum", "annual_fee_inr": 2999, "apr_monthly_pct": 3.25},
    "CARD_SECURED_FD": {"name": "Apex Pragati Secured FD Card", "annual_fee_inr": 0, "apr_monthly_pct": 2.99},
}

BANNED_MARKETING_PHRASES = ("guaranteed approval", "100% approved", "zero risk", "free money", "no credit check")


def mask_pan(pan: str) -> str:
    cleaned = (pan or "").strip().upper()
    return f"XXXXX{cleaned[5:]}" if len(cleaned) == 10 else "INVALID_PAN"


def is_valid_pan_format(pan: str) -> bool:
    return bool(PAN_REGEX.match((pan or "").strip().upper()))


def validate_marketing_copy(copy_text: str, marketing_consent: bool, dnd_registered: bool) -> Tuple[str, str]:
    if dnd_registered or not marketing_consent:
        return "BLOCKED_DND", "Outbound marketing blocked: customer is on DND or lacks opt-in consent."
    lowered = (copy_text or "").lower()
    for phrase in BANNED_MARKETING_PHRASES:
        if phrase in lowered:
            return "NEEDS_REVISION", f"Prohibited claim detected: '{phrase}'."
    if not any(tok in lowered for tok in ("fee", "apr", "t&c", "terms")):
        return "NEEDS_REVISION", "Missing mandatory fee/APR/T&C disclosure."
    return "APPROVED", "Compliant marketing pitch."


def calculate_eligible_limit_inr(cibil_score: int, monthly_income_inr: int, existing_emi_inr: int) -> Tuple[int, float, str]:
    foir = existing_emi_inr / max(monthly_income_inr, 1)
    if cibil_score < 650:
        return 0, foir, f"CIBIL {cibil_score} below unsecured minimum (650); FOIR={foir:.0%}."
    if foir > 0.55:
        return 0, foir, f"FOIR {foir:.0%} exceeds 55% ceiling."
    raw_limit = monthly_income_inr * 3 if cibil_score >= 750 else min(monthly_income_inr * 2, 200000)
    if foir > 0.40:
        raw_limit = int(raw_limit * 0.6)
    rounded = max(25000, (raw_limit // 5000) * 5000)
    return rounded, foir, f"MaxEligibleLimit=INR {rounded:,}, FOIR={foir:.0%}."
