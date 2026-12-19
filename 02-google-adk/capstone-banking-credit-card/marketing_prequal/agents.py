"""Marketing & Pre-Qualification Agents (Google ADK).

Agents:
  1. DndConsentPreCheckAgent       (BaseAgent) -> Deterministic TRAI DND / opt-in gate
  2. LeadSegmentationAgent         (LlmAgent)  -> Persona classification
  3. OfferPersonalizerAgent        (LlmAgent)  -> Card match + personalized pitch
  4. MarketingConsentGuardrailAgent(BaseAgent) -> Prohibited claims & fee/APR disclosure check (LoopAgent exit)
"""

import json
from typing import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent, LoopAgent, SequentialAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types

from shared.mock_banking_store import CARD_CATALOG, validate_marketing_copy


class DndConsentPreCheckAgent(BaseAgent):
    """Fail-fast gate: never invoke marketing LLMs for DND-registered or opted-out leads."""

    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        lead = context.session.state.get("lead_profile", {})
        consent = bool(lead.get("marketing_consent", False))
        dnd = bool(lead.get("dnd_registered", False))
        status, reason = validate_marketing_copy("fee T&C", consent, dnd)

        if status == "BLOCKED_DND":
            yield Event(
                author=self.name,
                content=types.Content(role="assistant", parts=[types.Part(text=reason)]),
                actions=EventActions(
                    escalate=True,
                    state_delta={
                        "marketing_status": "BLOCKED_DND",
                        "marketing_feedback": reason,
                        "marketing_pitch": "",
                        "recommended_card": "NONE",
                    },
                ),
            )
            return

        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text="Consent & DND check PASSED.")]),
            actions=EventActions(
                state_delta={
                    "marketing_status": "IN_PROGRESS",
                    "marketing_feedback": "None yet.",
                    "card_catalog_json": json.dumps(CARD_CATALOG, indent=2),
                }
            ),
        )


class MarketingConsentGuardrailAgent(BaseAgent):
    """Deterministic copy validator inside LoopAgent; escalates when compliant."""

    async def _run_async_impl(self, context: InvocationContext) -> AsyncGenerator[Event, None]:
        s = context.session.state
        if s.get("marketing_status") == "BLOCKED_DND":
            yield Event(
                author=self.name,
                content=types.Content(role="assistant", parts=[types.Part(text="Skipped: DND blocked.")]),
                actions=EventActions(escalate=True),
            )
            return

        lead = s.get("lead_profile", {})
        pitch = s.get("marketing_pitch", "")
        status, reason = validate_marketing_copy(
            pitch,
            bool(lead.get("marketing_consent", False)),
            bool(lead.get("dnd_registered", False)),
        )
        approved = status == "APPROVED"
        yield Event(
            author=self.name,
            content=types.Content(role="assistant", parts=[types.Part(text=f"{status}: {reason}")]),
            actions=EventActions(
                escalate=approved,
                state_delta={"marketing_status": status, "marketing_feedback": reason},
            ),
        )


def build_marketing_pipeline(model) -> SequentialAgent:
    """Build the segregated Marketing & Pre-Qualification ADK pipeline."""
    segmentation_agent = LlmAgent(
        name="lead_segmentation_agent",
        model=model,
        instruction=(
            "You are a retail banking growth marketer. Classify this lead into ONE persona "
            "(Salaried Tech, Frequent Flyer, Everyday Shopper, or Credit Builder) and explain in 1 sentence.\n"
            "Lead profile: {lead_profile}"
        ),
        output_key="marketing_segment",
    )

    offer_personalizer_agent = LlmAgent(
        name="offer_personalizer_agent",
        model=model,
        instruction=(
            "Pick the best card ID from the catalog for persona '{marketing_segment}' and draft a 3-sentence "
            "personalized marketing pitch in plain English.\n"
            "Rules:\n"
            "- NEVER promise 'guaranteed approval', '100% approved', or 'zero risk'.\n"
            "- ALWAYS state annual fee in INR and mention 'T&C apply'.\n"
            "- Start your response with 'Card: <CARD_ID>' on the first line.\n"
            "- Address this compliance feedback if any: {marketing_feedback}\n\n"
            "Catalog:\n{card_catalog_json}\nLead: {lead_profile}"
        ),
        output_key="marketing_pitch",
    )

    copy_refinement_loop = LoopAgent(
        name="marketing_copy_refinement_loop",
        max_iterations=2,
        sub_agents=[offer_personalizer_agent, MarketingConsentGuardrailAgent(name="marketing_consent_guardrail")],
    )

    return SequentialAgent(
        name="MarketingPrequalPipeline",
        sub_agents=[DndConsentPreCheckAgent(name="dnd_consent_precheck"), segmentation_agent, copy_refinement_loop],
    )
