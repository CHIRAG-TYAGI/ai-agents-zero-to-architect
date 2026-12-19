"""Business Recipe 2: FinTech Loan & Fraud Underwriting (4 Agents, Parallel Fan-Out).

Agents:
  1. kyc_agent                  -> Reads a mock identity-verification flag
  2. credit_risk_agent          -> Reviews credit score & loan-to-income ratio
  3. fraud_check_agent          -> Reads a mock IP-country-mismatch flag
  4. underwriter_decision_agent -> Synthesizes all 3 parallel reports into final verdict

Pattern: Parallel Fan-Out / Fan-In in one Pregel superstep + operator.add reducer.
"""

import operator
from typing import Annotated
from typing_extensions import TypedDict

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

from model_provider import get_llm


class LoanApplicationState(TypedDict):
    applicant_id: str
    credit_score: int
    annual_income: float
    loan_amount: float
    ip_country_mismatch: bool
    kyc_verified: bool
    # Reducer merges all 3 parallel agent reports cleanly without race conditions
    risk_reports: Annotated[list[str], operator.add]
    final_decision: str


def build_fintech_underwriting_graph():
    llm = get_llm(temperature=0)

    def kyc_agent(state: LoanApplicationState) -> dict:
        status = "PASS" if state["kyc_verified"] else "FAIL (missing ID verification)"
        return {"risk_reports": [f"[KYC Agent] {state['applicant_id']}: {status}"]}

    def credit_risk_agent(state: LoanApplicationState) -> dict:
        ratio = state["loan_amount"] / max(state["annual_income"], 1.0)
        resp = llm.invoke(
            [
                SystemMessage(content="You are a FinTech credit risk analyst. Give a 1-sentence risk assessment."),
                HumanMessage(
                    content=(
                        f"Credit score: {state['credit_score']}, "
                        f"Loan-to-income ratio: {ratio:.2f}, Loan: ${state['loan_amount']:,.0f}"
                    )
                ),
            ]
        )
        return {"risk_reports": [f"[Credit Risk Agent] {resp.content.strip()}"]}

    def fraud_check_agent(state: LoanApplicationState) -> dict:
        signal = (
            "HIGH RISK (mock IP country mismatch flag)"
            if state["ip_country_mismatch"]
            else "LOW RISK (mock IP country mismatch flag is clear)"
        )
        return {"risk_reports": [f"[Fraud Agent] {signal}"]}

    def underwriter_decision_agent(state: LoanApplicationState) -> dict:
        combined = "\n".join(state["risk_reports"])
        resp = llm.invoke(
            [
                SystemMessage(
                    content=(
                        "For this synthetic training demo, act as a sample underwriter. Based on all 3 mock reports, "
                        "output APPROVE, MANUAL_REVIEW, or REJECT with a 2-sentence justification. "
                        "Do not present it as a real lending decision."
                    )
                ),
                HumanMessage(content=combined),
            ]
        )
        return {"final_decision": resp.content}

    workflow = StateGraph(LoanApplicationState)
    workflow.add_node("kyc_agent", kyc_agent)
    workflow.add_node("credit_risk_agent", credit_risk_agent)
    workflow.add_node("fraud_check_agent", fraud_check_agent)
    workflow.add_node("underwriter_decision_agent", underwriter_decision_agent)

    # Fan-out: all 3 compliance agents execute in parallel in the first superstep
    workflow.add_edge(START, "kyc_agent")
    workflow.add_edge(START, "credit_risk_agent")
    workflow.add_edge(START, "fraud_check_agent")

    # Fan-in: underwriter waits until all 3 parallel branches complete
    workflow.add_edge("kyc_agent", "underwriter_decision_agent")
    workflow.add_edge("credit_risk_agent", "underwriter_decision_agent")
    workflow.add_edge("fraud_check_agent", "underwriter_decision_agent")
    workflow.add_edge("underwriter_decision_agent", END)

    return workflow.compile()


if __name__ == "__main__":
    graph = build_fintech_underwriting_graph()
    result = graph.invoke(
        {
            "applicant_id": "Applicant-001 (synthetic)",
            "credit_score": 735,
            "annual_income": 95000.0,
            "loan_amount": 30000.0,
            "ip_country_mismatch": True,
            "kyc_verified": True,
            "risk_reports": [],
            "final_decision": "",
        }
    )
    print("\n--- Parallel Agent Reports ---")
    for r in result["risk_reports"]:
        print(" ", r)
    print("\n--- Final Underwriting Decision ---\n", result["final_decision"])
