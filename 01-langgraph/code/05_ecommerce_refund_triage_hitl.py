"""Business Recipe 1: E-Commerce Customer Support & Refund Ops (3 Agents + HITL).

Agents:
  1. triage_agent     -> Classifies ticket category ('refund', 'shipping', 'faq')
  2. policy_agent     -> Checks order DB & return eligibility
  3. resolution_agent -> Executes resolution; triggers interrupt() if refund > $100

Pattern: Conditional Routing + Human-in-the-Loop (interrupt + Command).
"""

from typing import Annotated, Literal
from typing_extensions import TypedDict

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command

from model_provider import get_llm

MOCK_ORDERS = {
    "ORD-101": {"item": "Noise-Cancelling Headphones", "amount": 180.0, "days_since_delivery": 8},
    "ORD-102": {"item": "USB-C Cable", "amount": 18.0, "days_since_delivery": 5},
    "ORD-103": {"item": "Mechanical Keyboard", "amount": 125.0, "days_since_delivery": 45},
}


class SupportState(TypedDict):
    messages: Annotated[list, add_messages]
    order_id: str
    category: Literal["refund", "shipping", "faq"]
    refund_amount: float
    eligible: bool
    policy_notes: str
    final_response: str


def build_ecommerce_support_graph():
    llm = get_llm(temperature=0)

    def triage_agent(state: SupportState) -> dict:
        user_text = state["messages"][-1].content
        resp = llm.invoke(
            [
                SystemMessage(
                    content=(
                        "Classify the support request into one word: refund, shipping, or faq. "
                        "Reply with ONLY that single lowercase word."
                    )
                ),
                HumanMessage(content=user_text),
            ]
        )
        cat = resp.content.strip().lower()
        if cat not in ("refund", "shipping", "faq"):
            cat = "faq"
        return {"category": cat}

    def policy_agent(state: SupportState) -> dict:
        order = MOCK_ORDERS.get(state["order_id"])
        if not order:
            return {
                "eligible": False,
                "refund_amount": 0.0,
                "policy_notes": f"Order {state['order_id']} not found.",
            }

        eligible = order["days_since_delivery"] <= 30
        note = (
            f"Item: {order['item']} (${order['amount']}), "
            f"delivered {order['days_since_delivery']} days ago -> "
            f"{'ELIGIBLE (within 30-day window)' if eligible else 'INELIGIBLE (past 30-day window)'}."
        )
        return {
            "eligible": eligible,
            "refund_amount": order["amount"] if eligible else 0.0,
            "policy_notes": note,
        }

    def resolution_agent(state: SupportState) -> dict:
        if state["category"] == "refund" and state.get("eligible"):
            amount = state["refund_amount"]
            if amount > 100.0:
                decision = interrupt(
                    {
                        "order_id": state["order_id"],
                        "refund_amount": amount,
                        "reason": state["policy_notes"],
                        "question": f"Manager approval needed to refund ${amount:.2f} for {state['order_id']}. Approve?",
                    }
                )
                if not decision.get("approved", False):
                    return {
                        "final_response": (
                            f"SIMULATED: refund of ${amount:.2f} for {state['order_id']} "
                            "was declined by manager."
                        )
                    }

            return {
                "final_response": (
                    f"SIMULATED: refund of ${amount:.2f} for {state['order_id']} "
                    "was approved; no payment system was called."
                )
            }

        # Fallback: generate polite customer reply using policy notes
        resp = llm.invoke(
            [
                SystemMessage(content="You are an empathetic e-commerce support agent. Keep reply under 3 sentences."),
                HumanMessage(
                    content=f"Customer query: {state['messages'][-1].content}\nPolicy check: {state.get('policy_notes', 'General FAQ')}"
                ),
            ]
        )
        return {"final_response": resp.content}

    def route_after_triage(state: SupportState) -> Literal["policy_agent", "resolution_agent"]:
        if state["category"] in ("refund", "shipping"):
            return "policy_agent"
        return "resolution_agent"

    workflow = StateGraph(SupportState)
    workflow.add_node("triage_agent", triage_agent)
    workflow.add_node("policy_agent", policy_agent)
    workflow.add_node("resolution_agent", resolution_agent)

    workflow.add_edge(START, "triage_agent")
    workflow.add_conditional_edges("triage_agent", route_after_triage)
    workflow.add_edge("policy_agent", "resolution_agent")
    workflow.add_edge("resolution_agent", END)

    return workflow.compile(checkpointer=InMemorySaver())


if __name__ == "__main__":
    graph = build_ecommerce_support_graph()
    config = {"configurable": {"thread_id": "ecom-ticket-101"}}

    print("--- Running High-Value Refund Ticket (ORD-101: $180) ---")
    for event in graph.stream(
        {
            "messages": [("user", "I want a refund for order ORD-101, the headphones don't fit.")],
            "order_id": "ORD-101",
            "category": "refund",
            "refund_amount": 0.0,
            "eligible": False,
            "policy_notes": "",
            "final_response": "",
        },
        config=config,
        stream_mode="values",
    ):
        if event.get("policy_notes"):
            print("Policy:", event["policy_notes"])

    snapshot = graph.get_state(config)
    if snapshot.tasks and snapshot.tasks[0].interrupts:
        print("\n[HITL PAUSED]:", snapshot.tasks[0].interrupts[0].value)
        approved = input("Manager decision - approve refund? (y/n): ").strip().lower() == "y"
        final_state = graph.invoke(Command(resume={"approved": approved}), config=config)
        print("\n--- Final Resolution ---\n", final_state["final_response"])
