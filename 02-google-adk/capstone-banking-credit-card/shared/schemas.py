"""Pydantic data contracts for the Banking Credit Card Acquisition & Marketing system."""

from typing import Literal, Optional
from pydantic import BaseModel, Field


class LeadProfile(BaseModel):
    lead_id: str
    city: str
    monthly_income_inr: int
    primary_spend_category: Literal["travel", "groceries_upi", "dining_online", "first_time_credit"]
    existing_card_count: int = 0
    marketing_consent: bool = True
    dnd_registered: bool = False


class CreditApplication(BaseModel):
    application_id: str
    applicant_name: str
    pan_synthetic: str = Field(description="Synthetic PAN format e.g. ABCDE1234F (masked before LLM use)")
    age: int
    employment_type: Literal["salaried", "self_employed"]
    monthly_income_inr: int
    existing_monthly_emi_inr: int
    requested_card_id: str
    requested_limit_inr: int
    kyc_verified: bool = True
    cibil_score: int
    ip_country_mismatch: bool = False
    recent_applications_30d: int = 1


class UnderwritingSummary(BaseModel):
    decision: Literal["APPROVE", "MANUAL_REVIEW", "REJECT"]
    approved_limit_inr: int
    guardrail_triggered: bool = False
    guardrail_reason: str = ""
    nbo_card_id: Optional[str] = None
