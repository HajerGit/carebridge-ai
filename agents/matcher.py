"""
agents/matcher.py — Agent 3: Clinic & Coverage Matcher

Scores each of the 15 synthetic clinics against the patient's extracted needs
and returns the top 3 matches with confidence scores (0–100%).
If the best score is below 85%, triggers human handoff.

Scoring weights (additive, max 100 points):
  Borough match:                +40 pts
  Care need in services:        +30 pts
  Insurance accepted (or
    sliding_scale for uninsured): +20 pts
  Language match:               +10 pts
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from state import CareBridgeState
from watsonx_client import query_granite, WATSONX_AVAILABLE

# ---------------------------------------------------------------------------
# Load clinic data once at import time
# ---------------------------------------------------------------------------
_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "clinics.json")

with open(_DATA_PATH, encoding="utf-8") as _f:
    _CLINICS: list[dict] = json.load(_f)

# Map extracted care-need names to the service labels used in clinics.json
# (They already match, but kept explicit for clarity.)
_SERVICE_ALIASES: dict[str, str] = {
    "prenatal": "prenatal",
    "primary_care": "primary_care",
    "pediatrics": "pediatrics",
    "dental": "dental",
    "mental_health": "mental_health",
}

# Language name as detected by Agent 1 → label used in clinic data
_LANGUAGE_MAP: dict[str, str] = {
    "English": "English",
    "Spanish": "Spanish",
    "Chinese": "Chinese",
    "Arabic": "Arabic",
}


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def _score_clinic(clinic: dict, care_need: str, insurance: str,
                  borough: str, language: str) -> float:
    """Return a 0–100 score for one clinic given extracted patient fields."""
    score = 0

    # Borough match (+40)
    if borough and clinic.get("borough", "").lower() == borough.lower():
        score += 40

    # Care need in services (+30)
    service_key = _SERVICE_ALIASES.get(care_need, care_need)
    if service_key and service_key in clinic.get("services", []):
        score += 30

    # Insurance accepted (+20)
    accepted = [i.lower() for i in clinic.get("insurance_accepted", [])]
    if insurance:
        ins_lower = insurance.lower()
        if ins_lower in accepted:
            score += 20
        elif ins_lower == "uninsured" and clinic.get("sliding_scale", False):
            score += 20

    # Language match (+10)
    clinic_langs = [lang.lower() for lang in clinic.get("languages", [])]
    if language and language.lower() in clinic_langs:
        score += 10

    return float(score)


# ---------------------------------------------------------------------------
# Optional watsonx narration
# ---------------------------------------------------------------------------

def _watsonx_narrate(top_clinics: list[dict], state: CareBridgeState) -> str | None:
    """Ask IBM Granite to narrate the top matches in plain language."""
    if not WATSONX_AVAILABLE:
        return None
    names = [c["name"] for c in top_clinics[:3]]
    prompt = (
        f"A patient in {state.borough or 'an NYC borough'} needs {state.care_need or 'care'} "
        f"and has {state.insurance or 'unknown'} insurance. "
        f"The top matching clinics are: {', '.join(names)}. "
        "In one sentence, explain why the top match is well-suited for this patient."
    )
    return query_granite(prompt)


# ---------------------------------------------------------------------------
# Main agent function
# ---------------------------------------------------------------------------

def run_matcher(state: CareBridgeState) -> CareBridgeState:
    """
    Agent 3 — Clinic & Coverage Matcher.

    Populates: matched_clinics, best_confidence, human_handoff (if < 85%),
               handoff_reason, agent_reasoning["matcher"].
    """
    scores: list[tuple[float, dict]] = []
    for clinic in _CLINICS:
        s = _score_clinic(
            clinic,
            state.care_need,
            state.insurance,
            state.borough,
            state.detected_language,
        )
        scores.append((s, clinic))

    # Sort descending by score
    scores.sort(key=lambda x: x[0], reverse=True)

    top3 = []
    for score, clinic in scores[:3]:
        entry = dict(clinic)         # copy so we don't mutate the loaded data
        entry["confidence"] = round(score, 1)
        top3.append(entry)

    state.matched_clinics = top3
    state.best_confidence = top3[0]["confidence"] if top3 else 0.0

    # Confidence threshold
    THRESHOLD = 85.0
    if state.best_confidence < THRESHOLD:
        state.human_handoff = True
        state.handoff_reason = (
            f"Best clinic match confidence is {state.best_confidence:.0f}% "
            f"(threshold: {THRESHOLD:.0f}%). "
            "A care navigator will help find the right clinic."
        )

    # Optional watsonx narration
    narration = _watsonx_narrate(top3, state)

    # Reasoning log
    top_names = [f"{c['name']} ({c['confidence']}%)" for c in top3]
    reasoning = (
        f"Scored {len(_CLINICS)} clinics. "
        f"Top 3: {'; '.join(top_names)}. "
        f"Best confidence: {state.best_confidence:.0f}%. "
        f"Handoff triggered: {state.human_handoff}."
    )
    if narration:
        reasoning += f" IBM Granite narration: {narration}"

    state.agent_reasoning["matcher"] = reasoning
    return state
