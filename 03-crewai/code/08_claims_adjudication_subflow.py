"""Business Recipe 4 (CrewAI): Healthcare / Insurance Claims Adjudication.

Flow + Isolated Audit Crew:
  1. intake_and_cap (Flow) -> Deterministic plan cap & eligible math
  2. audit_crew (2 Agents) -> Policy Auditor + Medical Coder isolated inside Crew
  3. payout_crew (1 Agent) -> Final payout decision from clean audit summary
"""

from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crewai.flow.flow import Flow, listen, start

from model_provider import get_crewai_llm


class ClaimFlowState(BaseModel):
    claim_id: str = "CLM-8842"
    plan_tier: str = "Gold"
    diagnosis_code: str = "M54.5"
    procedure_code: str = "97110"
    billed_amount: float = 950.0
    coverage_note: str = ""
    audit_summary: str = ""
    payout_decision: str = ""


class ClaimsAdjudicationFlow(Flow[ClaimFlowState]):
    @start()
    def intake_and_cap(self):
        cap = 5000.0 if self.state.plan_tier.lower() == "gold" else 1500.0
        eligible = min(self.state.billed_amount, cap)
        self.state.coverage_note = (
            f"Mock code-pair check: PASS. Plan '{self.state.plan_tier}' cap=${cap:.0f}; eligible amount=${eligible:.2f}."
        )
        return self.state.coverage_note

    @listen(intake_and_cap)
    def run_audit_team_crew(self):
        llm = get_crewai_llm(temperature=0)
        auditor = Agent(
            role="Policy Auditor",
            goal="Verify plan cap and coverage eligibility strictly from provided facts.",
            backstory="Insurance compliance auditor.",
            llm=llm,
            allow_delegation=False,
        )
        coder = Agent(
            role="Medical Coder",
            goal="Produce a 1-2 sentence audit summary without inventing numbers.",
            backstory="Certified claims coding specialist.",
            llm=llm,
            allow_delegation=False,
        )
        t1 = Task(description=f"Verify coverage note: {self.state.coverage_note}", expected_output="Coverage confirmation.", agent=auditor)
        t2 = Task(
            description=f"Summarize Claim {self.state.claim_id} ({self.state.diagnosis_code}/{self.state.procedure_code}) with coverage.",
            expected_output="1-2 sentence audit summary.",
            agent=coder,
            context=[t1],
        )
        res = Crew(agents=[auditor, coder], tasks=[t1, t2], process=Process.sequential).kickoff()
        self.state.audit_summary = res.raw.strip()
        return self.state.audit_summary

    @listen(run_audit_team_crew)
    def payout_decision_step(self):
        llm = get_crewai_llm(temperature=0)
        approver = Agent(
            role="Claims Payout Approver",
            goal="Issue a clear 2-sentence final payout decision.",
            backstory="Senior insurance claims adjudicator.",
            llm=llm,
            allow_delegation=False,
        )
        task = Task(
            description=f"Approve/decide payout for {self.state.claim_id} based on:\n{self.state.audit_summary}",
            expected_output="2-sentence payout decision.",
            agent=approver,
        )
        res = Crew(agents=[approver], tasks=[task], process=Process.sequential).kickoff()
        self.state.payout_decision = res.raw.strip()
        return self.state.payout_decision


if __name__ == "__main__":
    flow = ClaimsAdjudicationFlow()
    decision = flow.kickoff()
    print("\n--- Audit Summary ---\n", flow.state.audit_summary)
    print("\n--- Final Payout Decision ---\n", decision)
