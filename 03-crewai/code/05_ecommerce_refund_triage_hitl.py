"""Business Recipe 1 (CrewAI): E-Commerce Customer Support & Refund Ops.

Flow + Crew:
  1. triage_ticket (Crew Agent) -> Classifies ticket ('refund', 'shipping', 'faq')
  2. policy_check (Deterministic Flow step) -> Checks MOCK_ORDERS 30-day window
  3. resolution_router (@router) -> Pauses for manager approval if refund > $100
"""

from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crewai.flow.flow import Flow, listen, router, start

from model_provider import get_crewai_llm

MOCK_ORDERS = {
    "ORD-101": {"item": "Noise-Cancelling Headphones", "amount": 180.0, "days_since_delivery": 8},
    "ORD-102": {"item": "USB-C Cable", "amount": 18.0, "days_since_delivery": 5},
}


class SupportFlowState(BaseModel):
    order_id: str = "ORD-101"
    customer_message: str = "I want a refund for order ORD-101, headphones don't fit."
    category: str = "refund"
    eligible: bool = False
    refund_amount: float = 0.0
    policy_notes: str = ""
    final_response: str = ""


class EcommerceSupportFlow(Flow[SupportFlowState]):
    @start()
    def triage_ticket(self):
        llm = get_crewai_llm(temperature=0)
        triage = Agent(
            role="Support Triage Classifier",
            goal="Classify support messages into one lowercase word: refund, shipping, or faq.",
            backstory="Fast customer support router.",
            llm=llm,
            allow_delegation=False,
        )
        task = Task(
            description=f"Classify into ONE word (refund, shipping, or faq): {self.state.customer_message}",
            expected_output="One lowercase word: refund, shipping, or faq.",
            agent=triage,
        )
        cat = Crew(agents=[triage], tasks=[task], process=Process.sequential).kickoff().raw.strip().lower()
        self.state.category = cat if cat in ("refund", "shipping", "faq") else "refund"
        return self.state.category

    @listen(triage_ticket)
    def deterministic_policy_check(self):
        order = MOCK_ORDERS.get(self.state.order_id)
        if not order:
            self.state.eligible = False
            self.state.policy_notes = f"Order {self.state.order_id} not found."
            return
        self.state.eligible = order["days_since_delivery"] <= 30
        self.state.refund_amount = order["amount"] if self.state.eligible else 0.0
        self.state.policy_notes = (
            f"Item: {order['item']} (${order['amount']}), delivered {order['days_since_delivery']} days ago -> "
            f"{'ELIGIBLE' if self.state.eligible else 'INELIGIBLE'}."
        )

    @router(deterministic_policy_check)
    def route_resolution(self):
        if self.state.category == "refund" and self.state.eligible:
            return "hitl_approval" if self.state.refund_amount > 100.0 else "auto_refund"
        return "standard_reply"

    @listen("hitl_approval")
    def manager_approval(self):
        print(f"\n[HITL PAUSED]: {self.state.policy_notes}")
        ok = input(f"Manager decision - approve ${self.state.refund_amount:.2f} refund? (y/n): ").strip().lower() == "y"
        if ok:
            self.state.final_response = (
                f"SIMULATED: refund of ${self.state.refund_amount:.2f} for {self.state.order_id} approved."
            )
        else:
            self.state.final_response = f"Refund of ${self.state.refund_amount:.2f} declined by manager."
        return self.state.final_response

    @listen("auto_refund")
    def auto_approve_refund(self):
        self.state.final_response = f"SIMULATED: Auto-approved ${self.state.refund_amount:.2f} refund."
        return self.state.final_response

    @listen("standard_reply")
    def send_standard_reply(self):
        self.state.final_response = f"Policy summary: {self.state.policy_notes}"
        return self.state.final_response


if __name__ == "__main__":
    result = EcommerceSupportFlow().kickoff()
    print("\n--- Final Resolution ---\n", result)
