"""Business Recipe 3 (CrewAI): SaaS DevOps / SRE Incident Response Crew.

Agents (3 in Sequential Crew):
  1. Log Investigator -> Identifies probable root cause
  2. Runbook Specialist -> Proposes 3 safe mitigation steps
  3. Comms Lead -> Drafts public status-page update
"""

from crewai import Agent, Crew, Process, Task

from model_provider import get_crewai_llm


if __name__ == "__main__":
    llm = get_crewai_llm(temperature=0.1)
    incident_logs = (
        "Alert: 502 Bad Gateway spike on checkout-api (us-east-1)\n"
        "ERROR pool_exhausted: max_connections=100 reached on primary-db\n"
        "WARN deploy-v2.14.0 started 4m ago (added unindexed query on orders.customer_email)"
    )

    investigator = Agent(
        role="SRE Log Investigator",
        goal="Identify the root cause from production logs in 2 concise sentences.",
        backstory="Principal site reliability engineer.",
        llm=llm,
        allow_delegation=False,
    )
    runbook = Agent(
        role="DevOps Runbook Specialist",
        goal="Write 3 numbered safe mitigation steps including rollback consideration.",
        backstory="Experienced production incident responder.",
        llm=llm,
        allow_delegation=False,
    )
    comms = Agent(
        role="Incident Comms Lead",
        goal="Draft a crisp 2-sentence external status-page update without leaking internal secrets.",
        backstory="Clear customer communications specialist.",
        llm=llm,
        allow_delegation=False,
    )

    t1 = Task(description=f"Analyze logs:\n{incident_logs}", expected_output="2-sentence root cause.", agent=investigator)
    t2 = Task(description="Provide 3 numbered mitigation steps.", expected_output="3 numbered steps.", agent=runbook, context=[t1])
    t3 = Task(description="Draft external status update.", expected_output="2-sentence status update.", agent=comms, context=[t1, t2])

    crew = Crew(agents=[investigator, runbook, comms], tasks=[t1, t2, t3], process=Process.sequential, verbose=True)
    result = crew.kickoff()
    print("\n--- Root Cause ---\n", t1.output.raw)
    print("\n--- Mitigation Runbook ---\n", t2.output.raw)
    print("\n--- Status Update ---\n", result.raw)
