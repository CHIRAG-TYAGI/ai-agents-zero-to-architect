# Walkthrough: `02_structured_output_banking.py`

> **Code:** [`../code/02_structured_output_banking.py`](../code/02_structured_output_banking.py)

1. **Input:** Unstructured customer message (`"Hi, my Apex RuPay card was charged INR 4,500 twice..."`).
2. **Processing:** `llm.with_structured_output(BankingTicketSchema)` forces the LLM response into validated fields (`category`, `amount_inr`, `urgency`, `summary`).
3. **Output:** A typed `BankingTicketSchema` Pydantic instance (or clean fallback JSON parser if the chosen small model lacks native schema binding).
