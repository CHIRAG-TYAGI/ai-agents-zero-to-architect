"""LangGraph Credit & Policy Copilot agent (Local Offline Mode + Databricks Mode)."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
from typing import Any, TypedDict

from .config import CopilotConfig
from .databricks_backend import DatabricksBackend
from .local_store import (
    calculate_foir_eligibility,
    evaluate_underwriting_decision,
    get_applicant_risk_profile,
    search_credit_policy,
)


class CopilotState(TypedDict, total=False):
    applicant_id: str
    question: str
    applicant: dict[str, Any]
    foir: dict[str, Any]
    policy_hits: list[dict[str, Any]]
    decision_result: dict[str, Any]
    narrative: str
    trace_steps: list[str]


def _maybe_llm_narrative(
    config: CopilotConfig,
    backend: DatabricksBackend | None,
    state: CopilotState,
) -> str:
    """Generate an optional LLM narrative; defaults to deterministic summary at $0."""
    applicant = state["applicant"]
    foir = state["foir"]
    decision_res = state["decision_result"]
    policies = state["policy_hits"]

    deterministic_summary = (
        f"Applicant {applicant['applicant_id']} ({applicant['full_name']}) -> "
        f"Decision: {decision_res['decision']} | "
        f"Recommended Limit: Rs.{decision_res['recommended_limit_inr']:,.0f} | "
        f"FOIR: {foir['foir_ratio']:.2%} ({foir['foir_band']}). "
        f"Reasons: {' '.join(decision_res['reasons'])}"
    )

    if config.llm_provider == "deterministic" and config.mode != "databricks":
        return deterministic_summary

    prompt = (
        "You are a conservative FinTech credit underwriting copilot. "
        "Summarize the underwriting decision strictly from the verified facts below without inventing numbers.\n\n"
        f"Question: {state.get('question', 'Provide underwriting assessment.')}\n"
        f"Applicant: {json.dumps(applicant)}\n"
        f"FOIR Tool Output: {json.dumps(foir)}\n"
        f"Deterministic Gate Result: {json.dumps(decision_res)}\n"
        f"Cited Policy Chunks: {json.dumps([{'id': p['chunk_id'], 'text': p['chunk_text']} for p in policies])}\n"
    )

    if config.mode == "databricks" and backend is not None and config.llm_provider in ("databricks", "deterministic"):
        try:
            return backend.generate_narrative(prompt)
        except Exception as exc:  # noqa: BLE001
            return f"{deterministic_summary} (Databricks LLM fallback: {exc})"

    if config.llm_provider == "ollama":
        from langchain_ollama import ChatOllama

        llm = ChatOllama(model=os.getenv("OLLAMA_MODEL", "llama3.2"), temperature=0.0)
        return str(llm.invoke(prompt).content)

    if config.llm_provider == "openai":
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=0.0)
        return str(llm.invoke(prompt).content)

    return deterministic_summary


def _record_trace(
    config: CopilotConfig,
    backend: DatabricksBackend | None,
    trace_record: dict[str, Any],
) -> None:
    if config.mode == "databricks" and backend is not None:
        backend.log_trace(trace_record)
        return

    trace_path = Path(config.trace_log_path)
    with trace_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(trace_record) + "\n")


def run_copilot(
    applicant_id: str,
    question: str = "Evaluate credit eligibility and cite applicable policy rules.",
    config: CopilotConfig | None = None,
) -> dict[str, Any]:
    """Run the 4-step Credit & Policy Copilot graph and return structured output + trace."""
    cfg = config or CopilotConfig.from_env()
    backend = DatabricksBackend(cfg) if cfg.mode == "databricks" else None
    start_ts = time.perf_counter()

    def fetch_applicant(state: CopilotState) -> CopilotState:
        aid = state["applicant_id"]
        profile = (
            backend.get_applicant_risk_profile(aid)
            if backend is not None
            else get_applicant_risk_profile(aid)
        )
        steps = list(state.get("trace_steps", []))
        steps.append(f"tool:get_applicant_risk_profile({aid}) -> score={profile['credit_score']}, kyc={profile['kyc_status']}")
        return {"applicant": profile, "trace_steps": steps}

    def compute_foir(state: CopilotState) -> CopilotState:
        app = state["applicant"]
        foir_fn = (
            backend.calculate_foir_eligibility
            if backend is not None
            else calculate_foir_eligibility
        )
        foir = foir_fn(
            float(app["monthly_income_inr"]),
            float(app["existing_monthly_emi_inr"]),
            float(app["requested_limit_inr"]),
        )
        steps = list(state.get("trace_steps", []))
        steps.append(f"tool:calculate_foir_eligibility -> foir={foir['foir_ratio']:.2%} ({foir['foir_band']})")
        return {"foir": foir, "trace_steps": steps}

    def retrieve_policy(state: CopilotState) -> CopilotState:
        app = state["applicant"]
        foir = state["foir"]
        search_query = (
            f"{state.get('question', '')} KYC {app['kyc_status']} "
            f"credit score {app['credit_score']} FOIR {foir['foir_band']} {app['employment_type']}"
        )
        hits = (
            backend.search_credit_policy(search_query, top_k=3)
            if backend is not None
            else search_credit_policy(search_query, top_k=3)
        )
        steps = list(state.get("trace_steps", []))
        steps.append(f"rag:search_credit_policy -> cited {[h['chunk_id'] for h in hits]}")
        return {"policy_hits": hits, "trace_steps": steps}

    def synthesize_decision(state: CopilotState) -> CopilotState:
        decision_res = evaluate_underwriting_decision(state["applicant"], state["foir"])
        next_state: CopilotState = {
            **state,
            "decision_result": decision_res,
        }
        narrative = _maybe_llm_narrative(cfg, backend, next_state)
        steps = list(state.get("trace_steps", []))
        steps.append(f"policy_gate:evaluate -> {decision_res['decision']}")
        return {"decision_result": decision_res, "narrative": narrative, "trace_steps": steps}

    initial_state: CopilotState = {
        "applicant_id": applicant_id,
        "question": question,
        "trace_steps": [],
    }

    try:
        from langgraph.graph import END, START, StateGraph

        graph = StateGraph(CopilotState)
        graph.add_node("fetch_applicant", fetch_applicant)
        graph.add_node("compute_foir", compute_foir)
        graph.add_node("retrieve_policy", retrieve_policy)
        graph.add_node("synthesize_decision", synthesize_decision)
        graph.add_edge(START, "fetch_applicant")
        graph.add_edge("fetch_applicant", "compute_foir")
        graph.add_edge("compute_foir", "retrieve_policy")
        graph.add_edge("retrieve_policy", "synthesize_decision")
        graph.add_edge("synthesize_decision", END)
        final_state = graph.compile().invoke(initial_state)
        orchestrator = "langgraph"
    except ImportError:
        final_state = dict(initial_state)
        for step_fn in (fetch_applicant, compute_foir, retrieve_policy, synthesize_decision):
            final_state.update(step_fn(final_state))
        orchestrator = "sequential_fallback"

    latency_ms = round((time.perf_counter() - start_ts) * 1000.0, 2)
    output = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": cfg.mode,
        "orchestrator": orchestrator,
        "applicant_id": final_state["applicant"]["applicant_id"],
        "applicant": final_state["applicant"],
        "foir": final_state["foir"],
        "decision": final_state["decision_result"]["decision"],
        "recommended_limit_inr": final_state["decision_result"]["recommended_limit_inr"],
        "reasons": final_state["decision_result"]["reasons"],
        "cited_policies": final_state["policy_hits"],
        "narrative": final_state["narrative"],
        "trace_steps": final_state["trace_steps"],
        "foir_ratio": final_state["foir"]["foir_ratio"],
        "latency_ms": latency_ms,
    }
    _record_trace(cfg, backend, output)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Run FinTech Credit & Policy Copilot.")
    parser.add_argument("--applicant", default="APP-1001", help="Synthetic applicant ID (APP-1001..APP-1004)")
    parser.add_argument(
        "--question",
        default="Evaluate credit eligibility and cite applicable policy rules.",
        help="Underwriter question",
    )
    args = parser.parse_args()
    result = run_copilot(args.applicant, args.question)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
