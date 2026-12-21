"""Lesson 1 (LangChain): Pure LCEL Runnable Pipeline (NO LLM or API key required!).

Demonstrates:
  - RunnableLambda and RunnableParallel composed with the pipe operator `|`
  - .invoke() for single inputs and .batch() for parallel batch execution
  - Optional live LLM summary step when RUN_LIVE_LLM=1
"""

import os
from langchain_core.runnables import RunnableLambda, RunnableParallel


def normalize_ticket(data: dict) -> dict:
    text = data["raw_ticket"].strip().lower()
    return {"clean_text": text}


def count_words(data: dict) -> int:
    return len(data["clean_text"].split())


def classify_category(data: dict) -> str:
    txt = data["clean_text"]
    if any(w in txt for w in ("refund", "return", "broken")):
        return "refund"
    if any(w in txt for w in ("stolen", "block", "fraud")):
        return "card_security"
    return "general"


def format_output(data: dict) -> dict:
    return {
        "ticket_preview": data["normalized"]["clean_text"][:55],
        "word_count": data["word_count"],
        "category": data["category"],
    }


def build_lcel_pipeline():
    chain = (
        RunnableLambda(normalize_ticket)
        | RunnableParallel(
            normalized=lambda x: x,
            word_count=RunnableLambda(count_words),
            category=RunnableLambda(classify_category),
        )
        | RunnableLambda(format_output)
    )
    return chain


if __name__ == "__main__":
    chain = build_lcel_pipeline()

    print("--- Single .invoke() ---")
    single = chain.invoke({"raw_ticket": "  Urgent! Order ORD-101 headphones broken  "})
    print(single)

    print("\n--- Batch .batch() ---")
    batch_results = chain.batch(
        [
            {"raw_ticket": "  Please block my card ending 4421, stolen! "},
            {"raw_ticket": "  Where can I download my monthly statement? "},
        ]
    )
    for item in batch_results:
        print(" ", item)

    if os.getenv("RUN_LIVE_LLM") == "1":
        from langchain_core.output_parsers import StrOutputParser
        from langchain_core.prompts import ChatPromptTemplate
        from model_provider import get_llm

        llm_chain = (
            ChatPromptTemplate.from_template("Write a 1-sentence polite ack for ticket category={category}: {ticket_preview}")
            | get_llm(temperature=0)
            | StrOutputParser()
        )
        print("\n--- Optional Live LLM Ack ---\n", llm_chain.invoke(single))
