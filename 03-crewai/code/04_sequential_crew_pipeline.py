"""Lesson 4 (CrewAI): Sequential Multi-Agent Crew (Task context chaining).

Demonstrates:
  - Researcher Agent -> Writer Agent inside Crew(process=Process.sequential)
  - Task(context=[research_task]) passing upstream output cleanly
"""

from crewai import Agent, Crew, Process, Task

from model_provider import get_crewai_llm


if __name__ == "__main__":
    llm = get_crewai_llm(temperature=0.2)

    researcher = Agent(
        role="AI Architect Researcher",
        goal="Compare agentic frameworks objectively in 3 crisp bullet points.",
        backstory="Senior distributed systems and AI architect.",
        llm=llm,
        allow_delegation=False,
    )
    writer = Agent(
        role="Technical Writer",
        goal="Turn research bullets into one clear beginner-friendly paragraph.",
        backstory="Writes crisp developer documentation.",
        llm=llm,
        allow_delegation=False,
    )

    research_task = Task(
        description="Compare when a team should choose CrewAI vs LangGraph vs Google ADK in 3 bullet points.",
        expected_output="3 concise technical bullet points.",
        agent=researcher,
    )
    write_task = Task(
        description="Turn the research bullets into one clear beginner-friendly paragraph.",
        expected_output="A single clear summary paragraph.",
        agent=writer,
        context=[research_task],
    )

    crew = Crew(
        agents=[researcher, writer],
        tasks=[research_task, write_task],
        process=Process.sequential,
        verbose=True,
    )
    result = crew.kickoff()
    print("\n--- Research Notes ---\n", research_task.output.raw)
    print("\n--- Final Draft ---\n", result.raw)
