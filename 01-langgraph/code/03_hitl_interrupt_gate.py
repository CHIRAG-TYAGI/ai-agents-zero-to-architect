"""Lesson 3: Human-in-the-Loop (HITL) Approval Agent.

Demonstrates:
  - interrupt() pausing execution inside a sensitive tool
  - Inspecting paused interrupt payload via graph.get_state(config)
  - Resuming execution via Command(resume=...)
  - Mandatory InMemorySaver checkpointer
"""

from typing import Annotated
from typing_extensions import TypedDict

from langchain_core.tools import tool
from langgraph.graph import StateGraph, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command

from model_provider import get_llm


@tool
def send_production_alert(channel: str, message: str) -> str:
    """Simulate an alert response; no external alerting service is connected."""
    human_decision = interrupt(
        {
            "action": "send_production_alert",
            "channel": channel,
            "message": message,
            "question": f"Approve sending alert to #{channel}: '{message}'?",
        }
    )
    if human_decision.get("approved", False):
        return f"SIMULATED: alert approved for #{channel}: {message}"
    return "SIMULATED: alert cancelled after human rejection."


tools = [send_production_alert]


class State(TypedDict):
    messages: Annotated[list, add_messages]


def build_hitl_agent():
    llm = get_llm(temperature=0).bind_tools(tools)

    def agent_node(state: State) -> dict:
        return {"messages": [llm.invoke(state["messages"])]}

    workflow = StateGraph(State)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", ToolNode(tools))

    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges("agent", tools_condition)
    workflow.add_edge("tools", "agent")

    return workflow.compile(checkpointer=InMemorySaver())


if __name__ == "__main__":
    graph = build_hitl_agent()
    config = {"configurable": {"thread_id": "hitl-demo-1"}}

    print("--- 1. Initial Run (Will pause at interrupt) ---")
    for event in graph.stream(
        {"messages": [("user", "Send a production alert to ops-oncall saying 'Database latency spiked'.")]},
        config=config,
        stream_mode="values",
    ):
        if "messages" in event:
            event["messages"][-1].pretty_print()

    snapshot = graph.get_state(config)
    if snapshot.tasks and snapshot.tasks[0].interrupts:
        payload = snapshot.tasks[0].interrupts[0].value
        print("\n[PAUSED AT INTERRUPT]:", payload)

        answer = input("\nApprove this action? (y/n): ").strip().lower() == "y"

        print("\n--- 2. Resuming with Human Decision ---")
        for event in graph.stream(Command(resume={"approved": answer}), config=config, stream_mode="values"):
            if "messages" in event:
                event["messages"][-1].pretty_print()
