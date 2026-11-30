"""
state.py — Shared JSON-serialisable state object for CareBridge AI.

All four agents read and write this single state instance.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CareBridgeState:
    # --- UI input ---
    raw_input: str = ""

    # --- Agent 1: Intake & Language Interpreter ---
    detected_language: str = ""
    care_need: str = ""
    insurance: str = ""
    borough: str = ""
    social_needs: list[str] = field(default_factory=list)

    # --- Agent 2: Red-Flag Gatekeeper ---
    red_flag_triggered: bool = False
    red_flag_terms: list[str] = field(default_factory=list)

    # --- Agent 3: Clinic & Coverage Matcher ---
    matched_clinics: list[dict] = field(default_factory=list)
    best_confidence: float = 0.0

    # --- Handoff (set by Agent 2 or Agent 3) ---
    human_handoff: bool = False
    handoff_reason: str = ""

    # --- Agent 4: Transit & Social-Needs Coordinator ---
    transit_plan: dict = field(default_factory=dict)
    social_links: dict = field(default_factory=dict)
    sliding_scale_checklist: list[str] = field(default_factory=list)
    intake_packet: dict = field(default_factory=dict)

    # --- Visible reasoning (populated by all agents) ---
    agent_reasoning: dict[str, str] = field(default_factory=dict)


def new_state(raw_input: str = "") -> CareBridgeState:
    """Return a fresh, empty CareBridgeState with the given raw input."""
    return CareBridgeState(raw_input=raw_input)


def state_to_dict(state: CareBridgeState) -> dict[str, Any]:
    """Serialise a CareBridgeState to a plain Python dict (for the JSON panel)."""
    return {
        "raw_input": state.raw_input,
        "detected_language": state.detected_language,
        "care_need": state.care_need,
        "insurance": state.insurance,
        "borough": state.borough,
        "social_needs": state.social_needs,
        "red_flag_triggered": state.red_flag_triggered,
        "red_flag_terms": state.red_flag_terms,
        "matched_clinics": state.matched_clinics,
        "best_confidence": state.best_confidence,
        "human_handoff": state.human_handoff,
        "handoff_reason": state.handoff_reason,
        "transit_plan": state.transit_plan,
        "social_links": state.social_links,
        "sliding_scale_checklist": state.sliding_scale_checklist,
        "intake_packet": state.intake_packet,
        "agent_reasoning": state.agent_reasoning,
    }


def dict_to_state(d: dict[str, Any]) -> CareBridgeState:
    """Deserialise a plain dict back into a CareBridgeState."""
    return CareBridgeState(
        raw_input=d.get("raw_input", ""),
        detected_language=d.get("detected_language", ""),
        care_need=d.get("care_need", ""),
        insurance=d.get("insurance", ""),
        borough=d.get("borough", ""),
        social_needs=d.get("social_needs", []),
        red_flag_triggered=d.get("red_flag_triggered", False),
        red_flag_terms=d.get("red_flag_terms", []),
        matched_clinics=d.get("matched_clinics", []),
        best_confidence=d.get("best_confidence", 0.0),
        human_handoff=d.get("human_handoff", False),
        handoff_reason=d.get("handoff_reason", ""),
        transit_plan=d.get("transit_plan", {}),
        social_links=d.get("social_links", {}),
        sliding_scale_checklist=d.get("sliding_scale_checklist", []),
        intake_packet=d.get("intake_packet", {}),
        agent_reasoning=d.get("agent_reasoning", {}),
    )
