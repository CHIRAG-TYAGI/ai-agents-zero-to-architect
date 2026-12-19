# Walkthrough: `04_supervisor_agent_routing.py`

> **Code:** [`../code/04_supervisor_agent_routing.py`](../code/04_supervisor_agent_routing.py)<br>
> **Pattern:** Supervisor routing between two specialist nodes (`researcher` and `writer`) via conditional edges.

```mermaid
flowchart TD
    START((START)) --> SUP["supervisor"]
    SUP -->|"next_step == 'researcher'"| RES["researcher"]
    SUP -->|"next_step == 'writer'"| WRI["writer"]
    RES --> SUP
    WRI --> SUP
    SUP -->|"next_step == 'FINISH'"| END((END))
```

## Initial Input (`START`)

```python
{
    "task": "When should a team choose LangGraph vs Google ADK?",
    "research_notes": "",
    "final_draft": "",
    "next_step": "researcher",
}
```

---

## Step-by-Step Execution

### Step 1 — `supervisor` (Pass 1)
- **Reads:** `research_notes = ""` (empty).
- **Output:** `{"next_step": "researcher"}`
- **`route_from_supervisor`:** Returns `"researcher"`.

### Step 2 — `researcher`
- **Reads:** `task = "When should a team choose LangGraph vs Google ADK?"`
- **What happens:** Calls LLM with an AI Architect researcher system prompt asking for 3 bullet points.
- **Output:** `{"research_notes": "<3 technical bullets comparing LangGraph and Google ADK>"}` *(example LLM output)*
- **Edge:** `researcher → supervisor`.

### Step 3 — `supervisor` (Pass 2)
- **Reads:** `research_notes` is populated; `final_draft = ""` (empty).
- **Output:** `{"next_step": "writer"}`
- **`route_from_supervisor`:** Returns `"writer"`.

### Step 4 — `writer`
- **Reads:** `task` and `research_notes`.
- **What happens:** Calls LLM with a technical writer prompt to synthesize 1 clear beginner-friendly paragraph.
- **Output:** `{"final_draft": "<1-paragraph explanation>"}` *(example LLM output)*
- **Edge:** `writer → supervisor`.

### Step 5 — `supervisor` (Pass 3)
- **Reads:** Both `research_notes` and `final_draft` are non-empty.
- **Output:** `{"next_step": "FINISH"}`
- **`route_from_supervisor`:** Sees `"FINISH"` → returns `END`.

---

## Final Output Returned

`result["research_notes"]` (3 technical bullets) and `result["final_draft"]` (the final paragraph).
