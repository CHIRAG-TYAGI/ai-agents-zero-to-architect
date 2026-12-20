# Walkthrough: `09_market_research_parallel_loop.py`

> **Code:** [`../code/09_market_research_parallel_loop.py`](../code/09_market_research_parallel_loop.py)

1. **Parallel `@start()` Analysts:** `analyze_langgraph`, `analyze_adk`, and `analyze_crewai` run concurrently.
2. **`@listen(and_(...)) write_strategy`:** Synthesizes all 3 findings into `strategy_brief`, increments `revision_count`.
3. **`@router(or_(write_strategy, rewrite_after_critique))`:** `Architecture Critic` Crew checks brief; loops via `"revise_brief"` up to `revision_count >= 2` or exits via `"done"`.
