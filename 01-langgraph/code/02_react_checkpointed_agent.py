"""Lesson 2: ReAct Tool-Calling Agent with Multi-Turn Memory.

Demonstrates:
  - add_messages reducer
  - ToolNode & tools_condition prebuilts
  - InMemorySaver checkpointer with thread_id persistence
"""

from typing import Annotated
from typing_extensions import TypedDict

from langchain_core.tools import tool
from langgraph.graph import StateGraph, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import InMemorySaver

from model_provider import get_llm


@tool
def multiply(a: float, b: float) -> float:
    """Multiply two numbers together."""
    return a * b


@tool
def lookup_framework_tip(framework: str) -> str:
    """Look up a quick architectural tip for a given agentic framework."""
    tips = {
        "langgraph": "Use LangGraph for cyclic state machines, checkpointing, and HITL.",
        "adk": "Use Google ADK for workflow/LLM agent separation, MCP, and A2A.",
        "strands": "Use AWS Strands + Bedrock AgentCore for isolated microVM execution.",
    }
    return tips.get(framework.lower(), f"No stored tip for {framework}.")


tools = [multiply, lookup_framework_tip]


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]


def build_agent():
    llm = get_llm(temperature=0).bind_tools(tools)

    def agent_node(state: AgentState) -> dict:
        response = llm.invoke(state["messages"])
        return {"messages": [response]}

    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", ToolNode(tools))

    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges("agent", tools_condition)
    workflow.add_edge("tools", "agent")

    return workflow.compile(checkpointer=InMemorySaver())


if __name__ == "__main__":
    graph = build_agent()
    config = {"configurable": {"thread_id": "study-session-1"}}

    print("--- Turn 1 ---")
    out1 = graph.invoke(
        {"messages": [("user", "Multiply 12 by 7, and give me a tip on langgraph.")]},
        config=config,
    )
    print(out1["messages"][-1].content)

    print("\n--- Turn 2 (Remembers Turn 1 via thread_id) ---")
    out2 = graph.invoke(
        {"messages": [("user", "What number did we just calculate, and which framework was the tip for?")]},
        config=config,
    )
    print(out2["messages"][-1].content)
