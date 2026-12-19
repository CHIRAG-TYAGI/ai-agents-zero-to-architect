"""Lesson 4: Multi-Agent Supervisor Pattern (Specialist Routing).

Demonstrates:
  - A Supervisor node routing work between two specialists ('researcher' and 'writer')
  - Structured routing decisions using conditional edges
  - Clean separation of responsibilities across nodes
"""

from typing import Literal
from typing_extensions import TypedDict

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END

from model_provider import get_llm


class TeamState(TypedDict):
    task: str
    research_notes: str
    final_draft: str
    next_step: Literal["researcher", "writer", "FINISH"]


def build_supervisor_team():
    llm = get_llm(temperature=0.2)

    def supervisor_node(state: TeamState) -> dict:
        if not state.get("research_notes"):
            return {"next_step": "researcher"}
        if not state.get("final_draft"):
            return {"next_step": "writer"}
        return {"next_step": "FINISH"}

    def researcher_node(state: TeamState) -> dict:
        resp = llm.invoke(
            [
                SystemMessage(content="You are a concise AI Architect researcher. List 3 crisp technical bullet points."),
                HumanMessage(content=f"Research topic: {state['task']}"),
            ]
        )
        return {"research_notes": resp.content}

    def writer_node(state: TeamState) -> dict:
        resp = llm.invoke(
            [
                SystemMessage(content="You are a technical writer. Turn research notes into one clear beginner-friendly paragraph."),
                HumanMessage(content=f"Task: {state['task']}\n\nNotes:\n{state['research_notes']}"),
            ]
        )
        return {"final_draft": resp.content}

    def route_from_supervisor(state: TeamState) -> Literal["researcher", "writer", "__end__"]:
        if state["next_step"] == "FINISH":
            return END
        return state["next_step"]

    workflow = StateGraph(TeamState)
    workflow.add_node("supervisor", supervisor_node)
    workflow.add_node("researcher", researcher_node)
    workflow.add_node("writer", writer_node)

    workflow.add_edge(START, "supervisor")
    workflow.add_conditional_edges("supervisor", route_from_supervisor)
    workflow.add_edge("researcher", "supervisor")
    workflow.add_edge("writer", "supervisor")

    return workflow.compile()


if __name__ == "__main__":
    graph = build_supervisor_team()
    result = graph.invoke(
        {
            "task": "When should a team choose LangGraph vs Google ADK?",
            "research_notes": "",
            "final_draft": "",
            "next_step": "researcher",
        }
    )
    print("\n--- Research Notes ---\n", result["research_notes"])
    print("\n--- Final Draft ---\n", result["final_draft"])
