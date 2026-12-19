# 03 — LangGraph Deep-Dive Internals & Interview Q&A

> Go beyond API usage: understand *how* LangGraph executes under the hood, how it fails in production, and how to answer senior interview questions.

---

## 1. Execution Model: Pregel / Bulk Synchronous Parallel (BSP)

LangGraph is inspired by **Google Pregel** (distributed graph processing). Execution runs in discrete **supersteps**:

1. **Plan:** Determine which nodes are active in this superstep (initially `START` → entry node; subsequently, nodes receiving messages/edges from the previous step).
2. **Execute:** All active nodes in the same superstep run (potentially in parallel for fan-out branches!) against the state snapshot from the start of the superstep.
3. **Update (Reducers):** State updates returned by nodes are applied atomically through each channel's **reducer** (`add_messages`, `operator.add`, or overwrite).
4. **Checkpoint:** Save the updated state snapshot to the configured checkpointer (`InMemorySaver`, `PostgresSaver`, etc.).
5. **Repeat** until no active nodes remain (`END`) or `recursion_limit` is hit.

**Why this matters in interviews:**
- Explaining **supersteps** immediately shows you understand *why* parallel branches can't accidentally clobber a list if you use a reducer (`Annotated[list, operator.add]`), and *why* invalid parallel writes to a non-reducer key raise an `InvalidUpdateError`!

---

## 2. State, Channels & Time-Travel Debugging

Every compiled graph with a checkpointer maintains a **checkpoint history** per `thread_id`:

- **`graph.get_state(config)`** → Current `StateSnapshot` (values, `next` pending nodes, active `tasks` & `interrupts`).
- **`graph.get_state_history(config)`** → Full chronological history of every superstep checkpoint.
- **Time-Travel / Forking:** You can pass a specific `checkpoint_id` inside `config["configurable"]` to replay from an earlier step, or call `graph.update_state(config, values)` to edit state manually before resuming!

---

## 3. Streaming Modes (Crucial for UX)

| `stream_mode` | What It Yields | Best For |
| :--- | :--- | :--- |
| `"values"` | Full `State` dict after each superstep | Simple debugging & state inspection |
| `"updates"` | Only the `{node_name: delta}` returned by each node | Efficient UIs showing step-by-step progress |
| `"messages"` | Token-by-token LLM chunks + metadata | Real-time ChatGPT-style token streaming |

---

## 4. Common Production Failure Modes (& Fixes)

1. **Infinite Tool Loops:** Model keeps calling a failing tool repeatedly.
   - *Fix:* Set `{"recursion_limit": 25}` in `config`, track a `step_count` in state, and return clear error strings from tools rather than crashing.
2. **Non-Serializable State:** Storing live DB connections, sockets, or lambdas in `State`.
   - *Fix:* Checkpointers serialize state using their configured serializer. Keep only values supported by that serializer in `State`; inject runtime resources via config or closures.
3. **Context Window Explosion:** Appending massive tool outputs (full HTML/logs) into `messages` via `add_messages`.
   - *Fix:* Summarize/trim messages in a pre-model node or store large blobs externally and keep references/IDs in `State`.
4. **Forgot `checkpointer` with `interrupt()`:** Graph cannot pause/resume across HTTP requests without persistence.
   - *Fix:* Always compile with a durable checkpointer (`PostgresSaver` / `SqliteSaver`) in multi-request APIs.

---

## 5. Top 10 LangGraph & Agentic Interview Q&A

**Q1: Why use LangGraph over a standard `while` loop calling an LLM?**
*A:* A plain `while` loop works for prototypes, but once you need durable state across HTTP requests, pause/resume for human approvals (`interrupt`), parallel fan-out/fan-in, state replay/time-travel, and clean separation of deterministic routing from LLM steps, you end up reinventing LangGraph's checkpointer + state-machine runtime.

**Q2: How does `add_messages` differ from `operator.add`?**
*A:* `operator.add` blindly concatenates lists. `add_messages` inspects message `id`s: new IDs append, matching IDs **update in place**, and `RemoveMessage` objects delete messages—essential for memory trimming and editing history.

**Q3: What happens if two parallel nodes update the same `State` key in one superstep?**
*A:* If the key has a reducer, LangGraph applies it to the updates; without one, multiple writes in the same superstep raise `InvalidUpdateError`. Reducers such as `operator.add` on lists are order-sensitive, so do not assume parallel updates can be merged in any arbitrary order.

**Q4: How does `interrupt()` work under the hood?**
*A:* `interrupt()` raises a special GraphInterrupt signal captured by the runtime, saves the exact superstep state (including pending tasks) to the checkpointer, and returns control to the caller. When resumed with `Command(resume=val)`, the node re-runs from its start (so side effects *before* `interrupt()` must be idempotent!) and `interrupt()` immediately returns `val`.

**Q5: Why should code *before* `interrupt()` in a node/tool be idempotent?**
*A:* Because on resume, LangGraph replays the interrupted node from the beginning of that node/task up to the `interrupt()` call—any non-idempotent DB write or API call before `interrupt()` would run twice! (Place `interrupt()` *before* side effects, or put the risky side effect in the node *after* approval.)

**Q6: How do you prevent runaway token costs in a multi-agent LangGraph?**
*A:* Cap `recursion_limit`, use deterministic conditional edges instead of LLM routers wherever possible, route simple triage to smaller/cheaper models, and trim/compact `messages` before LLM calls.

**Q7: When should you use Subgraphs?**
*A:* When an agent team has its own private internal state (e.g., noisy search scratchpad) that shouldn't pollute the parent graph's global state, or when reusing a modular multi-step component across workflows.

**Q8: `ToolNode` vs. custom tool execution node—when write your own?**
*A:* `ToolNode` handles standard parallel tool execution and error catching cleanly. Write a custom node when you need custom auth injection from config, per-tool rate limiting, or custom state mutations beyond appending `ToolMessage`s.

**Q9: How do you evaluate a LangGraph agent?**
*A:* Two layers: (1) **Node/Trajectory evals**—did the router/agent pick the expected path and tools on golden inputs? (2) **End-to-end LLM-as-judge / deterministic assertions** on final output + latency/token budgets, traced via LangSmith or OpenTelemetry.

**Q10: LangGraph vs. Google ADK vs. OpenAI Agents SDK—how do you decide?**
*A:* Pick **LangGraph** when complex cyclic state machines, durable checkpointing, and granular graph control are primary; **Google ADK** when you want code-first Workflow + LLM agents with native A2A/MCP and GCP/multi-language support; **OpenAI Agents SDK** for ultra-thin handoff-based loops.
