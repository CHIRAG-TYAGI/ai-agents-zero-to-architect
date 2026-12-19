"""Unit tests for the shared UI service layer (Marketing, Underwriting HITL, E2E + NBO)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared.schemas import CreditApplication, LeadProfile
from ui.service import evaluate_e2e, evaluate_marketing, evaluate_underwriting


class TestUiServiceLayer(unittest.TestCase):
    def test_marketing_dnd_and_approved_flows(self):
        dnd_lead = LeadProfile(
            lead_id="L1", city="Delhi", monthly_income_inr=80000, primary_spend_category="travel", dnd_registered=True
        )
        res_dnd = evaluate_marketing(dnd_lead, use_live_adk=False)
        self.assertEqual(res_dnd["marketing_status"], "BLOCKED_DND")

        ok_lead = LeadProfile(lead_id="L2", city="Delhi", monthly_income_inr=120000, primary_spend_category="travel")
        res_ok = evaluate_marketing(ok_lead, use_live_adk=False)
        self.assertEqual(res_ok["marketing_status"], "APPROVED")
        self.assertEqual(res_ok["recommended_card"], "CARD_MILES_PLATINUM")

    def test_underwriting_high_risk_override_and_hitl(self):
        fraud_app = CreditApplication(
            application_id="A1",
            applicant_name="Test User",
            pan_synthetic="ABCDE1234F",
            age=30,
            employment_type="salaried",
            monthly_income_inr=150000,
            existing_monthly_emi_inr=10000,
            requested_card_id="CARD_MILES_PLATINUM",
            requested_limit_inr=200000,
            cibil_score=800,
            ip_country_mismatch=True,
        )
        res_fraud = evaluate_underwriting(fraud_app, use_live_adk=False)
        self.assertEqual(res_fraud["final_decision"], "MANUAL_REVIEW")
        self.assertEqual(res_fraud["approved_limit_inr"], 0)
        self.assertEqual(res_fraud["masked_pan"], "XXXXX1234F")

        # High limit (> 3L) triggers HITL pause, then officer_approved=True approves
        hni_app = fraud_app.model_copy(update={"ip_country_mismatch": False, "requested_limit_inr": 450000})
        paused = evaluate_underwriting(hni_app, use_live_adk=False, officer_approved=None)
        self.assertTrue(paused["hitl_pending"])
        approved = evaluate_underwriting(hni_app, use_live_adk=False, officer_approved=True)
        self.assertFalse(approved["hitl_pending"])
        self.assertEqual(approved["final_decision"], "APPROVE")
        self.assertEqual(approved["approved_limit_inr"], 450000)

    def test_e2e_low_cibil_routes_to_secured_fd_nbo(self):
        lead = LeadProfile(lead_id="L3", city="Jaipur", monthly_income_inr=45000, primary_spend_category="first_time_credit")
        app = CreditApplication(
            application_id="A2",
            applicant_name="Test Builder",
            pan_synthetic="FGHIJ5678K",
            age=25,
            employment_type="salaried",
            monthly_income_inr=45000,
            existing_monthly_emi_inr=5000,
            requested_card_id="CARD_RUPAY_CASHBACK",
            requested_limit_inr=100000,
            cibil_score=600,
        )
        res = evaluate_e2e(lead, app, use_live_adk=False)
        self.assertEqual(res["underwriting"]["final_decision"], "REJECT")
        self.assertIn("Secured FD Card", res["customer_communication"])
        self.assertEqual(res["audit_record"]["masked_pan"], "XXXXX5678K")


if __name__ == "__main__":
    unittest.main()
