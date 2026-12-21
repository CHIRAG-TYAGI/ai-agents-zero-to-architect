"""Pure-Python unit tests for FinTech Credit & Policy Copilot ($0, offline)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.agent import run_copilot
from src.config import CopilotConfig
from src.evaluate import run_evaluation
from src.local_store import (
    calculate_foir_eligibility,
    get_applicant_risk_profile,
    search_credit_policy,
)


class TestCreditPolicyCopilot(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.cfg = CopilotConfig(
            mode="local",
            llm_provider="deterministic",
            catalog="workspace",
            schema="credit_copilot",
            sql_warehouse_id="",
            vs_endpoint="",
            vs_index="",
            llm_endpoint="",
            profile="free-ed",
            trace_log_path=str(Path(self._tmp.name) / "traces.jsonl"),
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_foir_calculation_bands(self) -> None:
        eligible = calculate_foir_eligibility(120000, 18000, 300000)
        self.assertEqual(eligible["foir_band"], "ELIGIBLE")
        self.assertAlmostEqual(eligible["foir_ratio"], 0.275, places=4)

        exceeds = calculate_foir_eligibility(65000, 31000, 200000)
        self.assertEqual(exceeds["foir_band"], "EXCEEDS_CAP_REJECT")

    def test_policy_retriever_ranks_kyc_rule_first(self) -> None:
        hits = search_credit_policy("PENDING_VIDEO_KYC VERIFIED gate", top_k=2)
        self.assertEqual(hits[0]["chunk_id"], "POL-01")

    def test_copilot_decisions_across_all_applicants(self) -> None:
        expected = {
            "APP-1001": "APPROVE",
            "APP-1002": "MANUAL_REVIEW",
            "APP-1003": "REJECT",
            "APP-1004": "MANUAL_REVIEW",
        }
        for applicant_id, expected_decision in expected.items():
            res = run_copilot(applicant_id, config=self.cfg)
            self.assertEqual(res["decision"], expected_decision)
            self.assertGreaterEqual(len(res["trace_steps"]), 4)

        trace_lines = Path(self.cfg.trace_log_path).read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(trace_lines), 4)

    def test_missing_applicant_raises(self) -> None:
        with self.assertRaises(KeyError):
            get_applicant_risk_profile("APP-9999")

    def test_golden_evaluation_passes_all_cases(self) -> None:
        report = run_evaluation(self.cfg)
        self.assertEqual(report["passed"], report["total"])
        self.assertEqual(report["pass_rate"], 1.0)


if __name__ == "__main__":
    unittest.main()
