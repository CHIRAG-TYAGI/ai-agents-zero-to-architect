"""Pydantic data contracts for the CrewAI Banking Credit Card Capstone."""

from typing import Literal
from pydantic import BaseModel, Field


class LeadProfile(BaseModel):
    lead_id: str
    city: str
    monthly_income_inr: int
    primary_spend_category: Literal["travel", "groceries_upi", "dining_online", "first_time_credit"]
    marketing_consent: bool = True
    dnd_registered: bool = False


class CreditApplication(BaseModel):
    application_id: str
    applicant_name: str
    pan_synthetic: str = Field(description="Synthetic PAN e.g. ABCDE1234F (masked before LLM use)")
    age: int
    employment_type: Literal["salaried", "self_employed"] = "salaried"
    monthly_income_inr: int
    existing_monthly_emi_inr: int
    requested_card_id: str
    requested_limit_inr: int
    kyc_verified: bool = True
    cibil_score: int
    ip_country_mismatch: bool = False
    recent_applications_30d: int = 1
