"""Pure Python unit tests for deterministic banking, DND, PII, and underwriting rules.

Runs in milliseconds with ZERO LLM, API key, or ADK dependency.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shared.mock_banking_store import (
    calculate_eligible_limit_inr,
    is_valid_pan_format,
    mask_pan,
    validate_marketing_copy,
)


class TestBankingDomainRules(unittest.TestCase):
    def test_pan_masking_hides_first_five_chars(self):
        self.assertTrue(is_valid_pan_format("ABCDE1234F"))
        self.assertFalse(is_valid_pan_format("INVALID123"))
        self.assertEqual(mask_pan("ABCDE1234F"), "XXXXX1234F")

    def test_dnd_blocks_marketing_even_with_compliant_copy(self):
        status, _ = validate_marketing_copy("Annual fee Rs 499. T&C apply.", marketing_consent=True, dnd_registered=True)
        self.assertEqual(status, "BLOCKED_DND")

    def test_banned_claim_and_missing_disclosure_force_revision(self):
        s1, _ = validate_marketing_copy("Get guaranteed approval today! T&C apply.", True, False)
        self.assertEqual(s1, "NEEDS_REVISION")

        s2, _ = validate_marketing_copy("Great cashback rewards on groceries.", True, False)
        self.assertEqual(s2, "NEEDS_REVISION")

        s3, _ = validate_marketing_copy("Earn 2% cashback. Annual fee INR 499, T&C apply.", True, False)
        self.assertEqual(s3, "APPROVED")

    def test_underwriting_limit_bands_and_foir_caps(self):
        # Low CIBIL -> 0 unsecured limit (eligible for Secured FD NBO)
        lim_low, _, _ = calculate_eligible_limit_inr(610, 50000, 5000)
        self.assertEqual(lim_low, 0)

        # High FOIR (> 55%) -> 0 unsecured limit
        lim_foir, foir, _ = calculate_eligible_limit_inr(780, 50000, 30000)
        self.assertGreater(foir, 0.55)
        self.assertEqual(lim_foir, 0)

        # Prime CIBIL (780), clean FOIR (10%) -> 3x income
        lim_prime, _, _ = calculate_eligible_limit_inr(780, 100000, 10000)
        self.assertEqual(lim_prime, 300000)


if __name__ == "__main__":
    unittest.main()
