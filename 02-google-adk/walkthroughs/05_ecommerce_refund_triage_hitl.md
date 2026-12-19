# Walkthrough: `05_ecommerce_refund_triage_hitl.py`

> **Code:** [`../code/05_ecommerce_refund_triage_hitl.py`](../code/05_ecommerce_refund_triage_hitl.py)  
> **Domain:** E-Commerce Support & Refunds (`ORD-101`, \$180 headphones, delivered 8 days ago).

## Initial State & Input
- **Session State:** `{"order_id": "ORD-101"}`
- **User Message:** `"I want a refund for order ORD-101, headphones don't fit."`

## Step-by-Step Trace
1. **`triage_agent` (`LlmAgent`):** Classifies ticket → writes `session.state["category"] = "refund"`.
2. **`policy_agent` (`BaseAgent`):** Looks up `MOCK_ORDERS["ORD-101"]` (`$180.0`, `8 <= 30` days) → writes `eligible=True`, `refund_amount=180.0`, `policy_notes=...`.
3. **`resolution_agent` (`BaseAgent`, Turn 1):** Sees `refund_amount > 100.0` and `manager_approved is None` → sets `hitl_pending=True` and emits `EventActions(escalate=True)`.
4. **Manager Decision (Turn 2):** Terminal accepts `y`/`n`, sets `session.state["manager_approved"] = True/False`, re-runs pipeline → outputs simulated approval or decline message.
