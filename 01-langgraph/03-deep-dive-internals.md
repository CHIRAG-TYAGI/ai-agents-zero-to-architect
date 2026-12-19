# 03 — LangGraph Deep-Dive Internals

> Go beyond API usage: understand *how* LangGraph executes under the hood and how to avoid production failure modes.

---

## 1. Execution Model: Pregel / Bulk Synchronous Parallel (BSP)

LangGraph is inspired by **Google Pregel** (distributed graph processing). Execution runs in discrete **supersteps**:

1. **Plan:** Determine which nodes are active in this superstep (initially `START` → entry node; subsequently, nodes receiving messages/edges from the previous step).
2. **Execute:** All active nodes in the same superstep run (potentially in parallel for fan-out branches!) against the state snapshot from the start of the superstep.
3. **Update (Reducers):** State updates returned by nodes are applied atomically through each channel's **reducer** (`add_messages`, `operator.add`, or overwrite).
4. **Checkpoint:** Save the updated state snapshot to the configured checkpointer (`InMemorySaver`, `PostgresSaver`, etc.).
5. **Repeat** until no active nodes remain (`END`) or `recursion_limit` is hit.

**Why this matters in production:**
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
