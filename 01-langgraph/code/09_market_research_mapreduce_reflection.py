"""Business Recipe 5: B2B Market Research & Strategy Brief (Send Map-Reduce + Reflection).

Agents:
  1. planner_agent            -> Splits a market question into N competitors/targets
  2. competitor_analyst_agent -> Dynamically spawned N times in parallel via Send()
  3. strategy_writer_agent    -> Synthesizes parallel findings into an executive brief
  4. critic_agent             -> Evaluates brief and triggers revision loop if needed

Pattern: Dynamic Map-Reduce (Send API) + Bounded Critique/Reflection Cycle.
"""

import operator
from typing import Annotated, Literal
from typing_extensions import TypedDict

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.types import Send

from model_provider import get_llm

MAX_REVISIONS = 2


class ResearchState(TypedDict):
    market_question: str
    targets: list[str]
    analyst_findings: Annotated[list[str], operator.add]
    strategy_brief: str
    critic_feedback: str
    revision_count: int
    approved: bool


class AnalystInput(TypedDict):
    market_question: str
    target: str


def build_market_research_graph():
    llm = get_llm(temperature=0.2)

    def planner_agent(state: ResearchState) -> dict:
        resp = llm.invoke(
            [
                SystemMessage(
                    content=(
                        "List exactly 3 competitor or framework names to compare for the user's question. "
                        "Use your existing knowledge only; do not claim to have performed live research. "
                        "Return ONLY a comma-separated list."
                    )
                ),
                HumanMessage(content=state["market_question"]),
            ]
        )
        targets = [t.strip() for t in resp.content.split(",") if t.strip()][:3]
        if not targets:
            targets = ["LangGraph", "Google ADK", "AWS Strands"]
        return {"targets": targets}

    def fan_out_analysts(state: ResearchState) -> list[Send]:
        """Dynamically spawn one parallel analyst node per target using Send()."""
        return [
            Send("competitor_analyst_agent", {"market_question": state["market_question"], "target": t})
            for t in state["targets"]
        ]

    def competitor_analyst_agent(state: AnalystInput) -> dict:
        resp = llm.invoke(
            [
                SystemMessage(
                    content=(
                        "You are a B2B competitive analyst. Using existing model knowledge only (no live research), "
                        "summarize 1 strength and 1 trade-off in 2 sentences. Note uncertainty."
                    )
                ),
                HumanMessage(content=f"Question: {state['market_question']}\nAnalyze: {state['target']}"),
            ]
        )
        return {"analyst_findings": [f"### {state['target']}\n{resp.content.strip()}"]}

    def strategy_writer_agent(state: ResearchState) -> dict:
        findings_block = "\n\n".join(state["analyst_findings"])
        feedback = state.get("critic_feedback", "")
        prompt = f"Findings:\n{findings_block}"
        if feedback:
            prompt += f"\n\nAddress this critic feedback:\n{feedback}"

        resp = llm.invoke(
            [
                SystemMessage(content="Write a concise 1-paragraph executive strategy recommendation."),
                HumanMessage(content=prompt),
            ]
        )
        return {"strategy_brief": resp.content, "revision_count": state.get("revision_count", 0) + 1}

    def critic_agent(state: ResearchState) -> dict:
        resp = llm.invoke(
            [
                SystemMessage(
                    content=(
                        "Check if the strategy brief gives a clear recommendation and trade-off. "
                        "Reply starting with APPROVE or REVISE followed by 1 sentence."
                    )
                ),
                HumanMessage(content=state["strategy_brief"]),
            ]
        )
        text = resp.content.strip()
        is_approved = text.upper().startswith("APPROVE")
        return {"approved": is_approved, "critic_feedback": text}

    def route_after_critic(state: ResearchState) -> Literal["strategy_writer_agent", "__end__"]:
        if state.get("approved") or state["revision_count"] >= MAX_REVISIONS:
            return END
        return "strategy_writer_agent"

    workflow = StateGraph(ResearchState)
    workflow.add_node("planner_agent", planner_agent)
    workflow.add_node("competitor_analyst_agent", competitor_analyst_agent)
    workflow.add_node("strategy_writer_agent", strategy_writer_agent)
    workflow.add_node("critic_agent", critic_agent)

    workflow.add_edge(START, "planner_agent")
    workflow.add_conditional_edges("planner_agent", fan_out_analysts, ["competitor_analyst_agent"])
    workflow.add_edge("competitor_analyst_agent", "strategy_writer_agent")
    workflow.add_edge("strategy_writer_agent", "critic_agent")
    workflow.add_conditional_edges("critic_agent", route_after_critic)

    return workflow.compile()


if __name__ == "__main__":
    graph = build_market_research_graph()
    result = graph.invoke(
        {
            "market_question": "Which agentic orchestration stack should an enterprise FinTech startup adopt?",
            "targets": [],
            "analyst_findings": [],
            "strategy_brief": "",
            "critic_feedback": "",
            "revision_count": 0,
            "approved": False,
        }
    )
    print("\n--- Targets Analyzed ---", result["targets"])
    print("\n--- Parallel Findings ---")
    for f in result["analyst_findings"]:
        print(f, "\n")
    print(f"--- Strategy Brief (Revisions: {result['revision_count']}) ---\n", result["strategy_brief"])
    print("Critic status:", "APPROVED" if result["approved"] else "NEEDS HUMAN REVIEW")
