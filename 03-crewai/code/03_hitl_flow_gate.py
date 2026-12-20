"""Lesson 3 (CrewAI): Human-in-the-Loop (HITL) Approval Gate inside a Flow.

Demonstrates:
  - Separating LLM alert drafting from deterministic HITL approval in Flow @router
  - Clean pause/confirm pattern before executing sensitive production actions
"""

from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crewai.flow.flow import Flow, listen, router, start

from model_provider import get_crewai_llm


class AlertState(BaseModel):
    channel: str = "ops-oncall"
    raw_issue: str = "Database latency spiked above 2000ms"
    drafted_alert: str = ""
    approved: bool = False
    final_status: str = ""


class HitlAlertFlow(Flow[AlertState]):
    @start()
    def draft_alert_with_crew(self):
        llm = get_crewai_llm(temperature=0)
        sre = Agent(
            role="SRE Alert Drafter",
            goal="Draft a clear 1-sentence alert message.",
            backstory="Concise on-call reliability engineer.",
            llm=llm,
            allow_delegation=False,
        )
        task = Task(
            description=f"Draft a 1-sentence alert for #{self.state.channel}: {self.state.raw_issue}",
            expected_output="One crisp alert sentence.",
            agent=sre,
        )
        res = Crew(agents=[sre], tasks=[task], process=Process.sequential).kickoff()
        self.state.drafted_alert = res.raw.strip()
        return self.state.drafted_alert

    @router(draft_alert_with_crew)
    def human_approval_gate(self):
        print(f"\n[HITL PAUSED] Channel: #{self.state.channel}\nDraft: {self.state.drafted_alert}")
        self.state.approved = input("Approve sending alert? (y/n): ").strip().lower() == "y"
        return "send_alert" if self.state.approved else "cancel_alert"

    @listen("send_alert")
    def execute_send(self):
        self.state.final_status = f"SIMULATED: Sent alert to #{self.state.channel}: {self.state.drafted_alert}"
        return self.state.final_status

    @listen("cancel_alert")
    def execute_cancel(self):
        self.state.final_status = "CANCELLED: Human rejected sending the production alert."
        return self.state.final_status


if __name__ == "__main__":
    out = HitlAlertFlow().kickoff()
    print("\n--- Final Result ---\n", out)
