# Walkthrough: `09_market_research_parallel_loop.py`

> **Code:** [`../code/09_market_research_parallel_loop.py`](../code/09_market_research_parallel_loop.py)  
> **Domain:** B2B Market Research (`ParallelAgent` Analysts + `LoopAgent` Critic Cycle).

## Initial State & Input
- **Session State:** `{"critic_feedback": "None yet.", "revision_count": 0}`
- **User Message:** `"Which agentic orchestration stack should an enterprise FinTech startup adopt?"`

## Step-by-Step Trace
1. **`ParallelCompetitorAnalysts` (`ParallelAgent`):** Runs 3 analysts simultaneously (`LangGraph`, `Google ADK`, `AWS Strands + AgentCore`) writing to `finding_langgraph`, `finding_adk`, and `finding_strands` (prevents semantic drift on small models!).
2. **`StrategyRefinementLoop` (`LoopAgent`, `max_iterations=2`):**
   - `strategy_writer_agent` synthesizes all 3 findings into `strategy_brief`.
   - `critic_agent` evaluates `strategy_brief` and writes `APPROVE ...` or `REVISE ...` to `critic_feedback`.
   - `loop_exit_checker` (`BaseAgent`) increments `revision_count` and sets `EventActions(escalate=True)` if `critic_feedback` starts with `APPROVE` (stopping the loop early).
