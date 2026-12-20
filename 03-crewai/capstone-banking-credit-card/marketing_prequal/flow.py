"""Marketing & Pre-Qualification Flow (CrewAI Flow + Focused 2-Agent Crew)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import BaseModel, Field
from crewai import Agent, Crew, Process, Task
from crewai.flow.flow import Flow, listen, or_, router, start

from shared.mock_banking_store import CARD_CATALOG, validate_marketing_copy
from shared.model_provider import get_crewai_llm
from shared.schemas import LeadProfile


class MarketingFlowState(BaseModel):
    lead: LeadProfile = Field(
        default_factory=lambda: LeadProfile(
            lead_id="LEAD-001", city="Bengaluru", monthly_income_inr=120000, primary_spend_category="travel"
        )
    )
    marketing_status: str = "PENDING"
    marketing_feedback: str = ""
    marketing_segment: str = ""
    marketing_pitch: str = ""
    revision_count: int = 0


class MarketingPrequalFlow(Flow[MarketingFlowState]):
    @start()
    def init_lead(self):
        return self.state.lead.lead_id

    @router(init_lead)
    def dnd_precheck_router(self):
        status, reason = validate_marketing_copy(
            "fee T&C", self.state.lead.marketing_consent, self.state.lead.dnd_registered
        )
        if status == "BLOCKED_DND":
            self.state.marketing_status = "BLOCKED_DND"
            self.state.marketing_feedback = reason
            return "blocked_dnd"
        return "run_marketing_crew"

    def _run_copy_crew(self):
        llm = get_crewai_llm(temperature=0.2)
        strategist = Agent(
            role="Banking Lead Segmentation Strategist",
            goal="Classify lead into one banking persona in 1 sentence.",
            backstory="Retail banking growth analyst.",
            llm=llm,
            allow_delegation=False,
        )
        copywriter = Agent(
            role="Compliant Credit Card Copywriter",
            goal="Pick best CARD_ID and draft a 3-sentence pitch including annual fee INR and 'T&C apply'. Never promise guaranteed approval.",
            backstory="BFSI compliant copywriter.",
            llm=llm,
            allow_delegation=False,
        )
        t1 = Task(
            description=f"Segment lead: {self.state.lead.model_dump_json()}",
            expected_output="One persona classification sentence.",
            agent=strategist,
        )
        t2 = Task(
            description=(
                f"Pick one card from:\n{json.dumps(CARD_CATALOG, indent=2)}\n"
                f"Address feedback if any: {self.state.marketing_feedback or 'None'}.\n"
                "Start with 'Card: <CARD_ID>', state INR annual fee, include 'T&C apply'."
            ),
            expected_output="Compliant 3-sentence pitch starting with Card: <CARD_ID>.",
            agent=copywriter,
            context=[t1],
        )
        Crew(agents=[strategist, copywriter], tasks=[t1, t2], process=Process.sequential).kickoff()
        self.state.marketing_segment = t1.output.raw.strip()
        self.state.marketing_pitch = t2.output.raw.strip()
        self.state.revision_count += 1

    @listen("run_marketing_crew")
    def generate_offer(self):
        self._run_copy_crew()

    @listen("revise_offer")
    def revise_offer(self):
        self._run_copy_crew()

    @router(or_(generate_offer, revise_offer))
    def compliance_copy_router(self):
        status, reason = validate_marketing_copy(
            self.state.marketing_pitch, self.state.lead.marketing_consent, self.state.lead.dnd_registered
        )
        self.state.marketing_status = status
        self.state.marketing_feedback = reason
        if status == "APPROVED" or self.state.revision_count >= 2:
            return "marketing_done"
        return "revise_offer"

    @listen(or_("blocked_dnd", "marketing_done"))
    def finish(self):
        return self.state


if __name__ == "__main__":
    out = MarketingPrequalFlow().kickoff()
    print("\n=== Marketing Flow Output ===")
    print("Status:", out.marketing_status, "| Reason:", out.marketing_feedback)
    print("Segment:", out.marketing_segment)
    print("Pitch:\n", out.marketing_pitch)
