# Walkthrough: `05_ecommerce_refund_triage_hitl.py`

> **Code:** [`../code/05_ecommerce_refund_triage_hitl.py`](../code/05_ecommerce_refund_triage_hitl.py)<br>
> **Domain:** Synthetic e-commerce support data. `ORD-101` is a mock order; no real refund is issued.

```mermaid
flowchart LR
    START((START)) --> T["triage_agent"]
    T -->|"refund / shipping"| P["policy_agent"]
    T -->|"faq"| R["resolution_agent"]
    P --> R
    R -->|"amount > $100"| H["interrupt: Manager Approval"]
    H -->|"Command(resume)"| END((END))
    R -->|"amount <= $100"| END
```

## Initial Input (`thread_id = "ecom-ticket-101"`)

```python
{
    "messages": [("user", "I want a refund for order ORD-101, the headphones don't fit.")],
    "order_id": "ORD-101",
    "category": "refund",
    "refund_amount": 0.0,
    "eligible": False,
    "policy_notes": "",
    "final_response": "",
}
```

---

## Step-by-Step Execution

### Step 1 — `triage_agent`
- **Reads:** Last message (`"I want a refund for order ORD-101..."`).
- **What happens:** LLM classifies ticket into `refund`, `shipping`, or `faq`. The order ID is supplied separately in the initial state; the model does not extract it.
- **Output:** `{"category": "refund"}`
- **Router `route_after_triage`:** `"refund"` → routes to `"policy_agent"`.

### Step 2 — `policy_agent`
- **Reads:** `order_id = "ORD-101"`.
- **What happens:** Looks up `MOCK_ORDERS["ORD-101"]` (`amount=180.0`, `days_since_delivery=8 <= 30`). Deterministic Python rule marks it eligible.
- **Output:**
  ```python
  {
      "eligible": True,
      "refund_amount": 180.0,
      "policy_notes": "Item: Noise-Cancelling Headphones ($180.0), delivered 8 days ago -> ELIGIBLE (within 30-day window).",
  }
  ```

### Step 3 — `resolution_agent` → **PAUSES at HITL (`$180 > $100`)**
- **Reads:** `category="refund"`, `eligible=True`, `refund_amount=180.0`.
- **What happens:** Code checks `if amount > 100.0:` and triggers `interrupt(...)`:
  ```python
  {
      "order_id": "ORD-101",
      "refund_amount": 180.0,
      "reason": "Item: Noise-Cancelling Headphones ($180.0), delivered 8 days ago -> ELIGIBLE (within 30-day window).",
      "question": "Manager approval needed to refund $180.00 for ORD-101. Approve?",
  }
  ```

### Step 4 — Resume with `Command(resume={"approved": True})` (or `False`)
- **Reads:** Manager input from terminal (`y` → `True`, `n` → `False`).
- **Output (`final_response`):**
  - If `y`: a simulated approval string; no payment system is called.
  - If `n`: a simulated decline string.
- **Edge:** `resolution_agent → END`.
  - These are simulated response strings; the script does not connect to an order or payment system.
