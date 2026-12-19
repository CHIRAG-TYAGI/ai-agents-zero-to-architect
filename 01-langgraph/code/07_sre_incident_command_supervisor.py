"""Business Recipe 3: SaaS DevOps / SRE Incident Response Copilot (4 Agents).

Agents:
  1. supervisor_agent       -> Dynamic router using Command(goto=..., update=...)
  2. log_investigator_agent -> Finds probable root cause from error logs
  3. runbook_agent          -> Proposes safe mitigation / rollback steps
  4. comms_agent            -> Drafts Slack incident update & customer status note

Pattern: Dynamic Multi-Agent Supervisor via Command(goto=...).
"""

from typing import Literal
from typing_extensions import TypedDict

from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command

from model_provider import get_llm


class IncidentState(TypedDict):
    alert_summary: str
    raw_logs: str
    root_cause: str
    mitigation_plan: str
    status_update: str


def build_devops_incident_graph():
    llm = get_llm(temperature=0.1)

    def supervisor_agent(
        state: IncidentState,
    ) -> Command[Literal["log_investigator_agent", "runbook_agent", "comms_agent", "__end__"]]:
        if not state.get("root_cause"):
            return Command(goto="log_investigator_agent")
        if not state.get("mitigation_plan"):
            return Command(goto="runbook_agent")
        if not state.get("status_update"):
            return Command(goto="comms_agent")
        return Command(goto=END)

    def log_investigator_agent(state: IncidentState) -> Command[Literal["supervisor_agent"]]:
        resp = llm.invoke(
            [
                SystemMessage(content="You are an SRE log analyst. Identify the root cause in 2 concise sentences."),
                HumanMessage(content=f"Alert: {state['alert_summary']}\nLogs:\n{state['raw_logs']}"),
            ]
        )
        return Command(goto="supervisor_agent", update={"root_cause": resp.content})

    def runbook_agent(state: IncidentState) -> Command[Literal["supervisor_agent"]]:
        resp = llm.invoke(
            [
                SystemMessage(content="You are a DevOps runbook specialist. Provide 3 numbered safe mitigation steps."),
                HumanMessage(content=f"Root cause:\n{state['root_cause']}"),
            ]
        )
        return Command(goto="supervisor_agent", update={"mitigation_plan": resp.content})

    def comms_agent(state: IncidentState) -> Command[Literal["supervisor_agent"]]:
        resp = llm.invoke(
            [
                SystemMessage(content="Draft a crisp 2-sentence customer status-page update (no internal secrets)."),
                HumanMessage(
                    content=f"Alert: {state['alert_summary']}\nRoot cause: {state['root_cause']}\nMitigation: {state['mitigation_plan']}"
                ),
            ]
        )
        return Command(goto="supervisor_agent", update={"status_update": resp.content})

    workflow = StateGraph(IncidentState)
    workflow.add_node("supervisor_agent", supervisor_agent)
    workflow.add_node("log_investigator_agent", log_investigator_agent)
    workflow.add_node("runbook_agent", runbook_agent)
    workflow.add_node("comms_agent", comms_agent)

    workflow.add_edge(START, "supervisor_agent")
    return workflow.compile()


if __name__ == "__main__":
    graph = build_devops_incident_graph()
    result = graph.invoke(
        {
            "alert_summary": "502 Bad Gateway spike on checkout-api (us-east-1)",
            "raw_logs": (
                "ERROR pool_exhausted: max_connections=100 reached on primary-db\n"
                "WARN deploy-v2.14.0 started 4m ago (added unindexed query on orders.customer_email)"
            ),
            "root_cause": "",
            "mitigation_plan": "",
            "status_update": "",
        }
    )
    print("\n--- Root Cause ---\n", result["root_cause"])
    print("\n--- Mitigation Runbook ---\n", result["mitigation_plan"])
    print("\n--- Status Update ---\n", result["status_update"])
