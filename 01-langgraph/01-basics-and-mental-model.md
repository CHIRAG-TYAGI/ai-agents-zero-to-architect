# 01 — LangGraph Basics & Mental Model

> Why LangGraph exists, how it differs from LangChain, and the 4 core primitives you need to build any stateful graph.

---

## 1. Why Graphs Instead of Chains?

Classic LLM chains are **DAGs** (Directed Acyclic Graphs): `Step 1 → Step 2 → Step 3`.
Real agents **cannot** be linear because they don't know upfront how many steps a task will take:
- Did the search query return enough info? If **no**, refine query and search **again** (a **cycle**).
- Did the generated code pass tests? If **no**, read traceback and fix **again** (a **cycle**).
- Is this action risky (e.g., refunding \$500)? **Pause** for human approval, then resume.

**LangGraph** models agent workflows as **stateful cyclic graphs**—giving you deterministic control over *how* execution loops, branches, checkpoints, and pauses.

---

## 2. LangChain vs. LangGraph

| | **LangChain** | **LangGraph** |
| :--- | :--- | :--- |
| **Role** | Model adapters, prompt templates, tools, document loaders, vector stores | Graph orchestration runtime for stateful, cyclic, multi-actor workflows |
| **Strength** | Swap LLM providers (`Ollama`, `Gemini`, `OpenAI`, `Claude`) with one interface | Cycles, branching, persistent checkpointing, streaming, HITL interrupts |
| **Do you need LangChain?** | `langchain-core` provides standard `BaseMessage` & `@tool` interfaces used cleanly inside LangGraph | LangGraph can run pure Python nodes even *without* any LLM! |

---

## 3. The 4 Core Primitives of LangGraph

### 1) `State` (Shared Memory for the Graph)
A `TypedDict` (or Pydantic `BaseModel`) defining the data structure every node reads from and writes to.

```python
from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages

class AgentState(TypedDict):
    # Without a reducer, returning {"count": 1} OVERWRITES count.
    step_count: int
    # With a reducer (add_messages), returning {"messages": [new_msg]} APPENDS!
    messages: Annotated[list, add_messages]
```

**Crucial Concept — Reducers:**
- **No `Annotated` reducer:** A sequential node update **replaces** the key. If multiple parallel nodes update that key in the same superstep, LangGraph raises an `InvalidUpdateError` rather than choosing an arbitrary winner.
- **`Annotated[list, operator.add]`:** Appends new list items onto existing items.
- **`Annotated[list, add_messages]`:** Smart chat-history reducer—appends new messages *and* updates existing messages if they share the same `id`.

---

### 2) `Nodes` (The Workers)
A node is just a Python function `(state: AgentState) -> dict` that reads the current state and returns a **partial dict update** (only the keys it wants to update).

```python
def researcher_node(state: AgentState) -> dict:
    return {"step_count": state["step_count"] + 1}
```

---

### 3) `Edges` (The Wiring)
Edges define where execution flows next:
- **`START` & `END`:** Special sentinel nodes marking entry and exit.
- **Normal Edge (`add_edge(A, B)`):** Always go from `A` to `B`.
- **Conditional Edge (`add_conditional_edges(A, router_fn)`):** Calls `router_fn(state)` which returns the name of the next node (or `END`).

---

### 4) `StateGraph` & `.compile()`
You build the blueprint on `StateGraph(AgentState)`, then call `.compile(checkpointer=...)` to freeze it into an executable graph (`invoke()`, `stream()`, `get_state()`).

```text
  START ──► [agent] ──(tools_condition)──► "tools" ──► [tools]
               │                                           │
               └──────────(no tool calls)──► END ◄─────────┘
```

---

## 4. Hands-On Check (No API Key Required!)
Run [`code/01_cyclic_state_graph.py`](./code/01_cyclic_state_graph.py) right now to see `State`, `Annotated` reducers, conditional edges, and a cyclic loop executing locally with **zero LLM cost**.
