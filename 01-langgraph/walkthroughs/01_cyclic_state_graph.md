# Walkthrough: `01_cyclic_state_graph.py`

> **Code:** [`../code/01_cyclic_state_graph.py`](../code/01_cyclic_state_graph.py)<br>
> **LLM Required?** No (`$0`, 100% deterministic Python).

```mermaid
flowchart LR
    START((START)) --> W["writer"]
    W --> R["reviewer"]
    R -->|"score < 8 & version < 3"| W
    R -->|"score >= 8 or version >= 3"| END((END))
```

## Initial Input (`START`)

```python
{
    "topic": "Why LangGraph uses cyclic graphs",
    "draft_version": 0,
    "quality_score": 2,
    "history": ["Started workflow"],
}
```

---

## Step-by-Step Execution

### Step 1 — `writer` (Cycle 1)
- **Reads from State:** `draft_version = 0`, `topic = "Why LangGraph uses cyclic graphs"`
- **What happens:** Increments `draft_version` by 1 and records an audit entry.
- **Node Output (partial update):**
  ```python
  {
      "draft_version": 1,
      "history": ["Writer produced draft v1 on 'Why LangGraph uses cyclic graphs'"],
  }
  ```
- **State after reducers:** `draft_version = 1`, `quality_score = 2`, `history` now has **2 items** (`operator.add` appended).

### Step 2 — `reviewer` (Cycle 1)
- **Reads from State:** `quality_score = 2`, `draft_version = 1`
- **What happens:** Adds `+4` to score (`min(10, 2 + 4) = 6`).
- **Node Output:**
  ```python
  {
      "quality_score": 6,
      "history": ["Reviewer scored draft v1 -> 6/10"],
  }
  ```
- **Router `route_after_review(state)`:** `quality_score` is `6` (`< 8`) and `draft_version` is `1` (`< 3`) → returns `"writer"` (loops back!).

### Step 3 — `writer` (Cycle 2)
- **Reads from State:** `draft_version = 1`
- **Node Output:** `{"draft_version": 2, "history": ["Writer produced draft v2 on 'Why LangGraph uses cyclic graphs'"]}`
- **State after reducers:** `draft_version = 2`, `history` has **4 items**.

### Step 4 — `reviewer` (Cycle 2)
- **Reads from State:** `quality_score = 6`, `draft_version = 2`
- **Node Output:** `{"quality_score": 10, "history": ["Reviewer scored draft v2 -> 10/10"]}`
- **Router `route_after_review(state)`:** `quality_score` is `10` (`>= 8`) → returns `END`.

---

## Final Output Returned

```python
{
    "topic": "Why LangGraph uses cyclic graphs",
    "draft_version": 2,
    "quality_score": 10,
    "history": [
        "Started workflow",
        "Writer produced draft v1 on 'Why LangGraph uses cyclic graphs'",
        "Reviewer scored draft v1 -> 6/10",
        "Writer produced draft v2 on 'Why LangGraph uses cyclic graphs'",
        "Reviewer scored draft v2 -> 10/10",
    ],
}
```
