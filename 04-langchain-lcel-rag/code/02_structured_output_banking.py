"""Lesson 2 (LangChain): Reliable Structured Output with Pydantic.

Demonstrates:
  - llm.with_structured_output(BankingTicketSchema)
  - Validated extraction of category, amount_inr, urgency, and action summary
"""

from typing import Literal, Optional
from pydantic import BaseModel, Field

from model_provider import get_llm


class BankingTicketSchema(BaseModel):
    category: Literal["disputed_charge", "card_block", "limit_increase", "general_faq"]
    card_last4: Optional[str] = Field(default=None, description="Last 4 digits if mentioned")
    amount_inr: Optional[float] = Field(default=None, description="Disputed or requested INR amount")
    urgency: Literal["low", "medium", "high"]
    action_summary: str = Field(description="1-sentence operational summary")


if __name__ == "__main__":
    llm = get_llm(temperature=0)
    structured_llm = llm.with_structured_output(BankingTicketSchema)

    ticket_text = (
        "Hi team, my Apex RuPay card ending 4421 was charged INR 4,500 twice at a merchant today. "
        "Please reverse the duplicate charge urgently!"
    )
    result: BankingTicketSchema = structured_llm.invoke(ticket_text)
    print("\n--- Validated Pydantic Output ---")
    print(result.model_dump_json(indent=2))
