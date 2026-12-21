# Walkthrough: `01_lcel_runnable_pipeline.py`

> **Code:** [`../code/01_lcel_runnable_pipeline.py`](../code/01_lcel_runnable_pipeline.py) (`$0`, runs offline by default).

1. **Input:** `{"raw_ticket": "  Urgent! Order ORD-101 headphones broken  "}`.
2. **Step 1 (`normalize_step` `RunnableLambda`):** Strips whitespace and lowercases text.
3. **Step 2 (`RunnableParallel`):** Runs two branches concurrently on the normalized dict:
   - `word_count` branch → counts tokens (`6`)
   - `category` branch → checks deterministic keywords (`"refund"`)
4. **Step 3 (`format_summary` `RunnableLambda`):** Merges parallel outputs into a structured summary dict; `.batch()` processes 2 tickets cleanly in one call.
