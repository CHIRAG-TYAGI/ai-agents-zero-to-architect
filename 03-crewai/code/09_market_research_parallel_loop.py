"""Business Recipe 5 (CrewAI): B2B Market Research (Parallel @start + Critique Loop).

Flow + Crews:
  1. Three parallel @start() analyst crews (LangGraph, Google ADK, CrewAI)
  2. @listen(and_(...)) -> Strategy Writer Crew
  3. @router(or_(...)) -> Critic Crew loop (max 2 revisions)
"""

from pydantic import BaseModel
from crewai import Agent, Crew, Process, Task
from crewai.flow.flow import Flow, and_, listen, or_, router, start

from model_provider import get_crewai_llm


class ResearchFlowState(BaseModel):
    question: str = "Which agentic orchestration stack should an enterprise FinTech startup adopt?"
    finding_langgraph: str = ""
    finding_adk: str = ""
    finding_crewai: str = ""
    strategy_brief: str = ""
    critic_feedback: str = ""
    revision_count: int = 0


class MarketResearchFlow(Flow[ResearchFlowState]):
    def _run_analyst(self, target: str) -> str:
        llm = get_crewai_llm(temperature=0.2)
        analyst = Agent(
            role=f"{target} Analyst",
            goal=f"Summarize 1 strength and 1 trade-off of {target} in 2 sentences.",
            backstory="Objective AI systems architect.",
            llm=llm,
            allow_delegation=False,
        )
        task = Task(description=f"{self.state.question} Evaluate: {target}.", expected_output="2 sentences.", agent=analyst)
        return Crew(agents=[analyst], tasks=[task], process=Process.sequential).kickoff().raw.strip()

    def _draft_brief(self):
        llm = get_crewai_llm(temperature=0.2)
        writer = Agent(
            role="Executive Strategy Writer",
            goal="Synthesize 3 analyses into 1 crisp recommendation paragraph.",
            backstory="Writes C-suite AI architecture briefs.",
            llm=llm,
            allow_delegation=False,
        )
        task = Task(
            description=(
                f"LangGraph: {self.state.finding_langgraph}\n"
                f"Google ADK: {self.state.finding_adk}\n"
                f"CrewAI: {self.state.finding_crewai}\n"
                f"Critic feedback: {self.state.critic_feedback or 'None'}"
            ),
            expected_output="One concise executive recommendation paragraph.",
            agent=writer,
        )
        self.state.strategy_brief = Crew(agents=[writer], tasks=[task], process=Process.sequential).kickoff().raw.strip()
        self.state.revision_count += 1

    @start()
    def analyze_langgraph(self):
        self.state.finding_langgraph = self._run_analyst("LangGraph")

    @start()
    def analyze_adk(self):
        self.state.finding_adk = self._run_analyst("Google ADK")

    @start()
    def analyze_crewai(self):
        self.state.finding_crewai = self._run_analyst("CrewAI")

    @listen(and_(analyze_langgraph, analyze_adk, analyze_crewai))
    def write_strategy(self):
        self._draft_brief()

    @listen("revise_brief")
    def rewrite_after_critique(self):
        self._draft_brief()

    @router(or_(write_strategy, rewrite_after_critique))
    def critique_router(self):
        if self.state.revision_count >= 2:
            self.state.critic_feedback = "APPROVE (Max revisions reached)."
            return "done"
        llm = get_crewai_llm(temperature=0)
        critic = Agent(
            role="Architecture Critic",
            goal="Start reply with APPROVE or REVISE followed by 1 sentence.",
            backstory="Strict technical reviewer.",
            llm=llm,
            allow_delegation=False,
        )
        task = Task(description=self.state.strategy_brief, expected_output="APPROVE or REVISE + 1 sentence.", agent=critic)
        fb = Crew(agents=[critic], tasks=[task], process=Process.sequential).kickoff().raw.strip()
        self.state.critic_feedback = fb
        return "done" if fb.upper().startswith("APPROVE") else "revise_brief"

    @listen("done")
    def finish(self):
        return self.state.strategy_brief


if __name__ == "__main__":
    flow = MarketResearchFlow()
    brief = flow.kickoff()
    print("\n--- Strategy Brief ---\n", brief)
    print("\n--- Critic Feedback ---\n", flow.state.critic_feedback)
