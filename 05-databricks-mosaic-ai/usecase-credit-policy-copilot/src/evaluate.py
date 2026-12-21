"""Golden-dataset evaluation runner simulating Mosaic AI Agent Evaluation."""

from __future__ import annotations

import json
from typing import Any

from .agent import run_copilot
from .config import CopilotConfig

GOLDEN_CASES: list[dict[str, Any]] = [
    {
        "applicant_id": "APP-1001",
        "question": "Is Aarav eligible for the requested 300k limit?",
        "expected_decision": "APPROVE",
        "expected_policy": "POL-03",
    },
    {
        "applicant_id": "APP-1002",
        "question": "Can we approve Priya automatically despite pending video KYC?",
        "expected_decision": "MANUAL_REVIEW",
        "expected_policy": "POL-01",
    },
    {
        "applicant_id": "APP-1003",
        "question": "Assess Rohan's EMI burden and credit score.",
        "expected_decision": "REJECT",
        "expected_policy": "POL-02",
    },
    {
        "applicant_id": "APP-1004",
        "question": "Evaluate Neha's credit score tier and requested limit.",
        "expected_decision": "MANUAL_REVIEW",
        "expected_policy": "POL-03",
    },
]


def run_evaluation(config: CopilotConfig | None = None) -> dict[str, Any]:
    """Run all golden cases and verify decision accuracy and policy grounding."""
    cfg = config or CopilotConfig.from_env()
    rows: list[dict[str, Any]] = []

    for case in GOLDEN_CASES:
        res = run_copilot(case["applicant_id"], case["question"], config=cfg)
        cited_ids = [p["chunk_id"] for p in res["cited_policies"]]
        decision_ok = res["decision"] == case["expected_decision"]
        citation_ok = case["expected_policy"] in cited_ids or any(
            case["expected_policy"] in r for r in res["reasons"]
        )
        rows.append(
            {
                "applicant_id": case["applicant_id"],
                "expected_decision": case["expected_decision"],
                "actual_decision": res["decision"],
                "decision_match": decision_ok,
                "policy_grounded": citation_ok,
                "cited_policies": cited_ids,
                "latency_ms": res["latency_ms"],
                "passed": decision_ok and citation_ok,
            }
        )

    passed_count = sum(1 for r in rows if r["passed"])
    return {
        "mode": cfg.mode,
        "total": len(rows),
        "passed": passed_count,
        "pass_rate": round(passed_count / len(rows), 4),
        "results": rows,
    }


def main() -> None:
    report = run_evaluation()
    print(json.dumps(report, indent=2))
    if report["passed"] != report["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
