# Walkthrough: `01_cyclic_flow_loop.py`

> **Code:** [`../code/01_cyclic_flow_loop.py`](../code/01_cyclic_flow_loop.py) (`$0`, no LLM required).

1. **Initial `DraftState`:** `draft_version=0`, `quality_score=2`, `history=["Started CrewAI Flow"]`.
2. **Step 1 (`@start writer_step`):** Increments `draft_version` to `1`, appends audit log.
3. **Step 2 (`@router reviewer_router`):** Raises `quality_score` to `6` (`< 8`) → returns `"revise"`.
4. **Step 3 (`@listen("revise") revise_step` → `writer_step`):** Increments `draft_version` to `2`.
5. **Step 4 (`reviewer_router`):** Raises `quality_score` to `10` (`>= 8`) → returns `"approved"` → `finalize` returns final `DraftState`.
