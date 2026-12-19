"""Business Recipe 1 (Google ADK): E-Commerce Customer Support & Refund Ops.

Agents:
  1. triage_agent     (LlmAgent)  -> Classifies ticket ('refund', 'shipping', 'faq')
  2. policy_agent     (BaseAgent) -> Deterministic lookup on MOCK_ORDERS
  3. resolution_agent (BaseAgent) -> Pauses for manager approval if refund > $100
"""

import asyncio
from typing import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from model_provider import get_adk_model

MOCK_ORDERS = {
    "ORD-101": {"item": "Noise-Cancelling Headphones", "amount": 180.0, "days_since_delivery": 8},
    "ORD-102": {"item": "USB-C Cable", "amount": 18.0, "days_since_delivery": 5},
    "ORD-103": {"item": "Mechanical Keyboard", "amount": 125.0, "days_since_delivery": 45},
}


class PolicyAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        state = context.session.state
        order_id = state.get("order_id", "")
        order = MOCK_ORDERS.get(order_id)
        if not order:
            delta = {"eligible": False, "refund_amount": 0.0, "policy_notes": f"Order {order_id} not found."}
        else:
            eligible = order["days_since_delivery"] <= 30
            note = (
                f"Item: {order['item']} (${order['amount']}), "
                f"delivered {order['days_since_delivery']} days ago -> "
                f"{'ELIGIBLE (within 30-day window)' if eligible else 'INELIGIBLE (past 30-day window)'}."
            )
            delta = {"eligible": eligible, "refund_amount": order["amount"] if eligible else 0.0, "policy_notes": note}

        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=delta["policy_notes"])]),
            actions=EventActions(state_delta=delta),
        )


class ResolutionAgent(BaseAgent):
    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        state = context.session.state
        category = state.get("category", "refund").strip().lower()
        order_id = state.get("order_id", "")
        amount = float(state.get("refund_amount", 0.0))

        if "refund" in category and state.get("eligible"):
            if amount > 100.0 and state.get("manager_approved") is None:
                msg = f"PAUSED: Manager approval required to refund ${amount:.2f} for {order_id}."
                yield Event(
                    author=self.name,
                    content=types.Content(role="assistant", parts=[types.Part(text=msg)]),
                    actions=EventActions(escalate=True, state_delta={"hitl_pending": True, "final_response": msg}),
                )
                return

            if amount > 100.0 and state.get("manager_approved") is False:
                msg = f"Refund of ${amount:.2f} for {order_id} was declined by manager."
            else:
                msg = f"SIMULATED: refund of ${amount:.2f} for {order_id} was approved; no payment system was called."
            yield Event(
                author=self.name,
                content=types.Content(role="assistant", parts=[types.Part(text=msg)]),
                actions=EventActions(state_delta={"hitl_pending": False, "final_response": msg}),
            )
            return

        msg = f"Policy check result for {order_id}: {state.get('policy_notes', 'Handled as general inquiry.')}"
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=msg)]),
            actions=EventActions(state_delta={"hitl_pending": False, "final_response": msg}),
        )


async def main():
    triage_agent = LlmAgent(
        name="triage_agent",
        model=get_adk_model(),
        instruction="Classify the support request into one word: refund, shipping, or faq. Reply with ONLY one word.",
        output_key="category",
    )
    pipeline = SequentialAgent(
        name="EcommerceSupportPipeline",
        sub_agents=[triage_agent, PolicyAgent(name="policy_agent"), ResolutionAgent(name="resolution_agent")],
    )

    app_name, user_id, session_id = "adk_ecom_demo", "customer_1", "ecom_101"
    session_service = InMemorySessionService()
    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        state={"order_id": "ORD-101"},
    )
    runner = Runner(agent=pipeline, app_name=app_name, session_service=session_service)

    print("--- Running High-Value Refund Ticket (ORD-101: $180) ---")
    async for _ in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text="I want a refund for order ORD-101, headphones don't fit.")]),
    ):
        pass

    session = await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)
    print("Policy:", session.state.get("policy_notes"))

    if session.state.get("hitl_pending"):
        print("\n[HITL PAUSED]:", session.state.get("final_response"))
        approved = input("Manager decision - approve refund? (y/n): ").strip().lower() == "y"
        session.state["manager_approved"] = approved

        async for _ in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part(text="Finalize refund decision for ORD-101.")]),
        ):
            pass
        session = await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)

    print("\n--- Final Resolution ---\n", session.state.get("final_response"))


if __name__ == "__main__":
    asyncio.run(main())
