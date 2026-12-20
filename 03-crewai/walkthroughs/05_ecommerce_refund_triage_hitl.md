# Walkthrough: `05_ecommerce_refund_triage_hitl.py`

> **Code:** [`../code/05_ecommerce_refund_triage_hitl.py`](../code/05_ecommerce_refund_triage_hitl.py)

1. **`@start triage_ticket`:** `Support Triage Classifier` agent classifies message into `refund`.
2. **`@listen deterministic_policy_check`:** Checks `MOCK_ORDERS["ORD-101"]` (`$180`, 8 days) → `eligible=True`, `refund_amount=180.0`.
3. **`@router route_resolution`:** Since `refund_amount > 100.0`, emits `"hitl_approval"` → terminal asks `y/n` → outputs simulated approval or decline.
