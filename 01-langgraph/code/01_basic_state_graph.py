"""Lesson 1: Pure LangGraph StateGraph (NO LLM or API key required!).

Demonstrates:
  - TypedDict State with an Annotated reducer (operator.add) vs overwrite fields
  - Nodes returning partial state updates
  - Cyclic loops via add_conditional_edges until a target condition is met
"""

import operator
from typing import Annotated, Literal
from typing_extensions import TypedDict

from langgraph.graph import StateGraph, START, END


class DraftState(TypedDict):
    topic: str
    draft_version: int
    quality_score: int
    # Reducer: every node returning {"history": [...]} APPENDS instead of overwriting
    history: Annotated[list[str], operator.add]


def writer_node(state: DraftState) -> dict:
    next_version = state["draft_version"] + 1
    return {
        "draft_version": next_version,
        "history": [f"Writer produced draft v{next_version} on '{state['topic']}'"],
    }


def reviewer_node(state: DraftState) -> dict:
    # Simulate quality improving with each revision
    new_score = min(10, state["quality_score"] + 4)
    return {
        "quality_score": new_score,
        "history": [f"Reviewer scored draft v{state['draft_version']} -> {new_score}/10"],
    }


def route_after_review(state: DraftState) -> Literal["writer", "__end__"]:
    """Cycle back to writer until quality_score >= 8 (or max 3 drafts)."""
    if state["quality_score"] >= 8 or state["draft_version"] >= 3:
        return END
    return "writer"


def build_graph():
    workflow = StateGraph(DraftState)
    workflow.add_node("writer", writer_node)
    workflow.add_node("reviewer", reviewer_node)

    workflow.add_edge(START, "writer")
    workflow.add_edge("writer", "reviewer")
    workflow.add_conditional_edges("reviewer", route_after_review)

    return workflow.compile()


if __name__ == "__main__":
    graph = build_graph()
    result = graph.invoke(
        {
            "topic": "Why LangGraph uses cyclic graphs",
            "draft_version": 0,
            "quality_score": 2,
            "history": ["Started workflow"],
        }
    )
    print("\n--- Final State ---")
    print(f"Topic:   {result['topic']}")
    print(f"Version: v{result['draft_version']} (Score: {result['quality_score']}/10)")
    print("Audit History:")
    for item in result["history"]:
        print(f"  - {item}")
