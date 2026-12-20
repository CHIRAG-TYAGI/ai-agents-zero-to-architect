"""Pure Python unit tests for CrewAI Banking Capstone deterministic rules."""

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


class TestCrewAiBankingRules(unittest.TestCase):
    def test_pan_validation_and_masking(self):
        self.assertTrue(is_valid_pan_format("ABCDE1234F"))
        self.assertFalse(is_valid_pan_format("BADPAN"))
        self.assertEqual(mask_pan("ABCDE1234F"), "XXXXX1234F")

    def test_marketing_dnd_and_copy_rules(self):
        self.assertEqual(validate_marketing_copy("Annual fee INR 499. T&C.", True, True)[0], "BLOCKED_DND")
        self.assertEqual(validate_marketing_copy("Guaranteed approval! T&C.", True, False)[0], "NEEDS_REVISION")
        self.assertEqual(validate_marketing_copy("Annual fee INR 499. T&C apply.", True, False)[0], "APPROVED")

    def test_credit_limit_calculation(self):
        self.assertEqual(calculate_eligible_limit_inr(610, 50000, 5000)[0], 0)
        self.assertEqual(calculate_eligible_limit_inr(780, 100000, 10000)[0], 300000)


if __name__ == "__main__":
    unittest.main()
