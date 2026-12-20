"""Lesson 1 (CrewAI): Pure Cyclic Flow Loop (NO LLM or API key required!).

Demonstrates:
  - Flow[DraftState] with a Pydantic BaseModel state
  - @start(), @listen(), and @router(or_(...)) cyclic refinement loop
  - Deterministic exit once quality_score >= 8 or draft_version >= 3
"""

from pydantic import BaseModel
from crewai.flow.flow import Flow, listen, or_, router, start


class DraftState(BaseModel):
    topic: str = "Why CrewAI pairs Flows with Crews"
    draft_version: int = 0
    quality_score: int = 2
    history: list[str] = ["Started CrewAI Flow"]


class CyclicDraftFlow(Flow[DraftState]):
    def _produce_draft(self):
        self.state.draft_version += 1
        self.state.history.append(
            f"Writer produced draft v{self.state.draft_version} on '{self.state.topic}'"
        )

    @start()
    def writer_step(self):
        self._produce_draft()

    @listen("revise")
    def revise_step(self):
        self._produce_draft()

    @router(or_(writer_step, revise_step))
    def reviewer_router(self):
        self.state.quality_score = min(10, self.state.quality_score + 4)
        self.state.history.append(
            f"Reviewer scored draft v{self.state.draft_version} -> {self.state.quality_score}/10"
        )
        if self.state.quality_score >= 8 or self.state.draft_version >= 3:
            return "approved"
        return "revise"

    @listen("approved")
    def finalize(self):
        return self.state


if __name__ == "__main__":
    flow = CyclicDraftFlow()
    result = flow.kickoff()
    print("\n--- Final Flow State ---")
    print(f"Topic:   {result.topic}")
    print(f"Version: v{result.draft_version} (Score: {result.quality_score}/10)")
    for item in result.history:
        print(f"  - {item}")
