"""Business Recipe 4: Healthcare / Insurance Claims Adjudication (4 Agents + Subgraph).

Agents:
  Parent Graph:
    1. intake_agent          -> Normalizes incoming claim fields
    2. medical_audit_subgraph (private state):
         a. policy_auditor_agent -> Applies a mock plan-tier cap
         b. medical_coder_agent  -> Checks a synthetic code pair against a demo allowlist
    3. payout_approver_agent -> Produces a sample summary or sends unknown pairs to manual review

Pattern: Subgraph with Private State Encapsulation.
"""

from typing_extensions import TypedDict

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

from model_provider import get_llm

MOCK_VALID_CODE_PAIRS = {("DX-001", "PROC-001")}


class ClaimParentState(TypedDict):
    claim_id: str
    plan_tier: str
    diagnosis_code: str
    procedure_code: str
    billed_amount: float
    audit_summary: str
    coding_valid: bool
    payout_decision: str


class MedicalAuditSubState(TypedDict):
    plan_tier: str
    diagnosis_code: str
    procedure_code: str
    billed_amount: float
    # Internal scratch data; only a sanitized summary and status are returned.
    coverage_notes: str
    coding_valid: bool
    audit_summary: str


def build_medical_audit_subgraph():
    def policy_auditor_agent(state: MedicalAuditSubState) -> dict:
        max_cap = 5000.0 if state["plan_tier"].lower() == "gold" else 1500.0
        covered = min(state["billed_amount"], max_cap)
        note = f"Plan '{state['plan_tier']}' cap=${max_cap:.0f}; eligible amount=${covered:.2f}."
        return {"coverage_notes": note}

    def medical_coder_agent(state: MedicalAuditSubState) -> dict:
        code_pair = (
            state["diagnosis_code"].strip().upper(),
            state["procedure_code"].strip().upper(),
        )
        coding_valid = code_pair in MOCK_VALID_CODE_PAIRS
        code_status = "PASS" if coding_valid else "REVIEW REQUIRED"
        return {
            "coding_valid": coding_valid,
            "audit_summary": (
                f"Mock code-pair check: {code_status}. {state['coverage_notes']}"
            ),
        }

    sub = StateGraph(MedicalAuditSubState)
    sub.add_node("policy_auditor_agent", policy_auditor_agent)
    sub.add_node("medical_coder_agent", medical_coder_agent)
    sub.add_edge(START, "policy_auditor_agent")
    sub.add_edge("policy_auditor_agent", "medical_coder_agent")
    sub.add_edge("medical_coder_agent", END)
    return sub.compile()


def build_insurance_claims_graph():
    llm = get_llm(temperature=0)
    audit_subgraph = build_medical_audit_subgraph()

    def intake_agent(state: ClaimParentState) -> dict:
        return {"plan_tier": state["plan_tier"].strip()}

    def run_audit_subgraph(state: ClaimParentState) -> dict:
        # Map public inputs into private state and return only the summary plus a safe status.
        sub_out = audit_subgraph.invoke(
            {
                "plan_tier": state["plan_tier"],
                "diagnosis_code": state["diagnosis_code"],
                "procedure_code": state["procedure_code"],
                "billed_amount": state["billed_amount"],
                "coverage_notes": "",
                "coding_valid": False,
                "audit_summary": "",
            }
        )
        return {
            "audit_summary": sub_out["audit_summary"],
            "coding_valid": sub_out["coding_valid"],
        }

    def payout_approver_agent(state: ClaimParentState) -> dict:
        if not state["coding_valid"]:
            return {
                "payout_decision": (
                    "MANUAL_REVIEW: code pair is not in the demo allowlist; "
                    "no payout decision was generated."
                )
            }

        resp = llm.invoke(
            [
                SystemMessage(
                    content=(
                        "This is a synthetic training example, not a real claim. "
                        "Give a concise sample adjudication summary; do not imply a real payout was approved."
                    )
                ),
                HumanMessage(content=f"Claim {state['claim_id']} Audit:\n{state['audit_summary']}"),
            ]
        )
        return {"payout_decision": resp.content}

    workflow = StateGraph(ClaimParentState)
    workflow.add_node("intake_agent", intake_agent)
    workflow.add_node("medical_audit_subgraph", run_audit_subgraph)
    workflow.add_node("payout_approver_agent", payout_approver_agent)

    workflow.add_edge(START, "intake_agent")
    workflow.add_edge("intake_agent", "medical_audit_subgraph")
    workflow.add_edge("medical_audit_subgraph", "payout_approver_agent")
    workflow.add_edge("payout_approver_agent", END)

    return workflow.compile()


if __name__ == "__main__":
    graph = build_insurance_claims_graph()
    result = graph.invoke(
        {
            "claim_id": "CLM-8842",
            "plan_tier": "Gold",
            "diagnosis_code": "DX-001",
            "procedure_code": "PROC-001",
            "billed_amount": 950.0,
            "audit_summary": "",
            "coding_valid": False,
            "payout_decision": "",
        }
    )
    print("\n--- Subgraph Audit Summary ---\n", result["audit_summary"])
    print("\n--- Final Payout Decision ---\n", result["payout_decision"])
