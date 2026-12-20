# 03 — CrewAI Deep-Dive Internals

> Understanding CrewAI's `Flow` event engine, structured outputs, `and_`/`or_` synchronization, token overhead, and production failure modes.

---

## 1. How CrewAI `Flow` Works Under the Hood

A `Flow[MyPydanticState]` maintains a typed `self.state` object and builds an event dependency graph from decorators:
- **`@start()`:** Multiple `@start()` methods fire concurrently when `flow.kickoff()` begins.
- **`@listen(and_(a, b))`:** Acts as a **fan-in barrier**—waits until **both** `a` and `b` complete before running.
- **`@listen(or_(a, b))`:** Fires as soon as **either** `a` or `b` completes.
- **`@router(fn)`:** Turns the return string (`"approved"` vs `"rejected"`) into a named event listened to by `@listen("approved")` / `@listen("rejected")`.

---

## 2. Structured Outputs & Task Chaining Inside Crews

* **`context=[task_1, task_2]`:** Passes upstream task outputs directly into downstream task prompts without manual string formatting.
* **`output_pydantic=MySchema`:** Forces a `Task` to return a validated Pydantic model (`result.pydantic`), avoiding brittle regex/prose parsing.
* **`Process.sequential` vs. `Process.hierarchical`:**
  - Use **`sequential`** for 90% of production tasks (cheaper, predictable, no extra manager LLM call).
  - Use **`hierarchical`** (`manager_llm=...`) only when task delegation order genuinely depends on runtime intermediate discoveries.

---

## 3. Token & Latency Considerations (Especially on 7B Models)

Every CrewAI `Agent` injects **`role` + `goal` + `backstory` + task `description` + `expected_output`** into the prompt:
1. Keep `backstory` concise (1–2 sentences) when running on smaller 7B models (`qwen2.5:7b` / `llama3.2`) with `num_ctx=4096`.
2. Set `allow_delegation=False` on worker agents unless delegation is explicitly required—otherwise agents may waste turns delegating back and forth.
3. Put deterministic math, PII masking, and compliance checks in **`Flow` Python steps**, not inside `Agent` tasks.

---

## 4. Common Production Failure Modes (& Fixes)

1. **Infinite `Flow` Router Loops:** A `@router` loops back on failure without a retry counter.
   - *Fix:* Track `revision_count` in `self.state` and enforce `if self.state.revision_count >= 2: return "done"`.
2. **Unconstrained Crew Ignoring Policy Rules:** Asking a role-playing agent to *"never approve high fraud"* via backstory alone.
   - *Fix:* Run deterministic Python guardrails in the `Flow` step *after* `crew.kickoff()` returns.
3. **Verbose Prompt Bloat:** Long backstories + verbose tool outputs blowing past context limits.
   - *Fix:* Trim inputs in `Flow` state before constructing `Task` descriptions and set `max_iter` on `Agent`.
