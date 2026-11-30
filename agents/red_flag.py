"""
agents/red_flag.py — Agent 2: Red-Flag Gatekeeper

Scans raw_input for emergency symptoms in all 4 languages.
On first match: sets red_flag_triggered=True, human_handoff=True,
records matched terms, and returns immediately.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from state import CareBridgeState

# ---------------------------------------------------------------------------
# Emergency keyword table
# category → list of lowercased phrases in all 4 languages
# ---------------------------------------------------------------------------

_RED_FLAG_KEYWORDS: dict[str, list[str]] = {
    "chest_pain": [
        # English
        "chest pain", "chest tightness", "chest pressure", "tight chest",
        "my chest hurts", "chest is tight", "chest hurts",
        # Spanish
        "dolor en el pecho", "dolor de pecho", "presión en el pecho",
        "opresión en el pecho", "pecho apretado",
        # Chinese
        "胸痛", "胸口痛", "胸闷", "胸部疼痛",
        # Arabic
        "ألم في الصدر", "ضيق في الصدر", "وجع الصدر",
    ],
    "difficulty_breathing": [
        # English
        "difficulty breathing", "can't breathe", "cannot breathe",
        "shortness of breath", "trouble breathing", "hard to breathe",
        "not breathing",
        # Spanish
        "dificultad para respirar", "no puedo respirar", "no puedo respirar bien",
        "falta de aire", "problemas para respirar",
        # Chinese
        "呼吸困难", "喘不过气", "无法呼吸",
        # Arabic
        "صعوبة في التنفس", "لا أستطيع التنفس", "ضيق التنفس",
    ],
    "heavy_bleeding": [
        # English
        "heavy bleeding", "severe bleeding", "hemorrhage", "bleeding badly",
        "losing a lot of blood",
        # Spanish
        "hemorragia", "sangrado severo", "sangrado abundante",
        "hemorragia severa",
        # Chinese
        "大量出血", "严重出血", "出血不止",
        # Arabic
        "نزيف حاد", "نزيف شديد", "نزيف غزير",
    ],
    "stroke_signs": [
        # English
        "stroke", "face drooping", "face droop", "arm weakness",
        "sudden weakness", "slurred speech", "sudden confusion",
        "cannot speak", "can't speak properly", "speech problem",
        # Spanish
        "derrame cerebral", "caída facial", "debilidad en el brazo",
        "debilidad repentina", "habla confusa",
        # Chinese
        "脑卒中", "中风", "面部下垂", "手臂无力", "语言困难",
        # Arabic
        "سكتة دماغية", "شلل الوجه", "ضعف الذراع", "صعوبة الكلام",
    ],
    "suicidal_thoughts": [
        # English
        "suicidal", "suicide", "want to die", "kill myself", "end my life",
        "self-harm", "self harm",
        # Spanish
        "suicida", "suicidio", "quiero morir", "matarme",
        "pensamientos suicidas",
        # Chinese
        "自杀", "想死", "结束生命",
        # Arabic
        "الانتحار", "أفكر في الانتحار", "أريد الموت",
    ],
    "severe_pregnancy_pain": [
        # English
        "severe pain in pregnancy", "pregnancy pain", "severe abdominal pain",
        "severe cramping while pregnant",
        # Spanish
        "dolor severo en el embarazo", "dolor abdominal severo",
        "dolor fuerte en el embarazo",
        # Chinese
        "孕期剧烈疼痛", "怀孕腹痛",
        # Arabic
        "ألم شديد أثناء الحمل", "ألم حاد في الحمل",
    ],
}

# Human-readable category labels for the reasoning text
_CATEGORY_LABELS: dict[str, str] = {
    "chest_pain": "chest pain",
    "difficulty_breathing": "difficulty breathing",
    "heavy_bleeding": "heavy bleeding",
    "stroke_signs": "stroke signs",
    "suicidal_thoughts": "suicidal thoughts",
    "severe_pregnancy_pain": "severe pain in pregnancy",
}


def run_red_flag(state: CareBridgeState) -> CareBridgeState:
    """
    Agent 2 — Red-Flag Gatekeeper.

    Returns immediately after the first emergency match.
    Populates: red_flag_triggered, red_flag_terms, human_handoff,
               handoff_reason, agent_reasoning["red_flag"].
    """
    lower = state.raw_input.lower()

    for category, keywords in _RED_FLAG_KEYWORDS.items():
        matched = [kw for kw in keywords if kw.lower() in lower]
        if matched:
            state.red_flag_triggered = True
            state.red_flag_terms = matched
            state.human_handoff = True
            label = _CATEGORY_LABELS.get(category, category)
            state.handoff_reason = (
                f"Emergency symptom detected: {label}. "
                "Call 911 immediately or go to the nearest emergency room."
            )
            state.agent_reasoning["red_flag"] = (
                f"🚨 Red flag triggered — category: '{label}'. "
                f"Matched term(s): {matched}. "
                "Patient routed to emergency escalation immediately. "
                "Agents 3 and 4 will NOT run."
            )
            return state

    # No flags found
    state.agent_reasoning["red_flag"] = (
        "No emergency symptoms detected. Safe to continue to Agents 3 and 4."
    )
    return state
