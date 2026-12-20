"""Lesson 2 (CrewAI): Tool-Using Agent with @tool.

Demonstrates:
  - @tool decorator from crewai.tools
  - Agent + Task + Crew(process=Process.sequential)
  - Note: Requires a tool-capable LLM (Gemini, OpenAI, or Ollama qwen2.5:7b / llama3.2)
"""

from crewai import Agent, Crew, Process, Task
from crewai.tools import tool

from model_provider import get_crewai_llm


@tool("Multiply Numbers")
def multiply(a: float, b: float) -> str:
    """Multiply two numbers a and b and return the product."""
    return str(a * b)


@tool("Framework Tip Lookup")
def lookup_framework_tip(framework: str) -> str:
    """Look up a quick architectural tip for an agentic framework."""
    tips = {
        "langgraph": "Use LangGraph for cyclic state machines, checkpointing, and HITL.",
        "adk": "Use Google ADK for Workflow/LLM agent separation, MCP, and A2A.",
        "crewai": "Use CrewAI Flows for deterministic control + focused Crews for role tasks.",
    }
    return tips.get(framework.lower(), f"No stored tip for {framework}.")


if __name__ == "__main__":
    llm = get_crewai_llm(temperature=0)
    assistant = Agent(
        role="AI Architect Assistant",
        goal="Answer math and framework questions accurately using tools.",
        backstory="You verify calculations and tips with your tools before replying.",
        tools=[multiply, lookup_framework_tip],
        llm=llm,
        allow_delegation=False,
        verbose=True,
    )
    task = Task(
        description="Multiply 12 by 7 using Multiply Numbers, and fetch a tip on crewai using Framework Tip Lookup.",
        expected_output="A concise 2-sentence answer with the product and the CrewAI tip.",
        agent=assistant,
    )
    crew = Crew(agents=[assistant], tasks=[task], process=Process.sequential, verbose=True)
    result = crew.kickoff()
    print("\n--- Crew Output ---\n", result.raw)
