"""
agents/transit.py — Agent 4: Transit & Social-Needs Coordinator

Produces three outputs:
  1. A synthetic public-transit plan to the top-matched clinic (keyed by borough).
  2. A sliding-scale fee document checklist (always the same 3 items).
  3. A social-needs-to-program mapping.
  4. A bilingual intake packet (dict with section keys in patient language + English).
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from state import CareBridgeState

# ---------------------------------------------------------------------------
# Synthetic transit plans — keyed by borough
# ---------------------------------------------------------------------------

_TRANSIT_PLANS: dict[str, dict] = {
    "Brooklyn": {
        "summary": "Take the 2 or 3 subway train to Borough Hall station (Brooklyn), then walk approximately 5 minutes east on Joralemon St.",
        "subway_lines": ["2", "3"],
        "destination_stop": "Borough Hall",
        "walk_estimate": "~5 min",
        "accessibility": "Borough Hall station has elevator access.",
    },
    "Queens": {
        "summary": "Take the 7 subway train toward Flushing–Main St and exit at your destination stop, then walk approximately 8 minutes.",
        "subway_lines": ["7"],
        "destination_stop": "Flushing–Main St",
        "walk_estimate": "~8 min",
        "accessibility": "Flushing–Main St station has elevator access.",
    },
    "Manhattan": {
        "summary": "Take the A, C, or E subway train to 34 St–Penn Station, then connect to the M15 bus northbound or walk to the clinic.",
        "subway_lines": ["A", "C", "E"],
        "destination_stop": "34 St–Penn Station",
        "walk_estimate": "~10 min or bus",
        "accessibility": "Penn Station has full elevator and ramp access.",
    },
    "Bronx": {
        "summary": "Take the 4 or 5 subway train to 161 St–Yankee Stadium (Bronx), then take the Bx6 bus for 3 stops.",
        "subway_lines": ["4", "5"],
        "destination_stop": "161 St–Yankee Stadium",
        "walk_estimate": "~3 bus stops (~5 min)",
        "accessibility": "161 St station has elevator access.",
    },
    "Staten Island": {
        "summary": "Take the Staten Island Ferry from Whitehall Terminal (Manhattan) to St. George Terminal (Staten Island), then take the S74 bus for approximately 10 minutes.",
        "subway_lines": ["Staten Island Ferry", "S74 bus"],
        "destination_stop": "St. George Terminal",
        "walk_estimate": "~10 min by bus",
        "accessibility": "St. George Terminal is fully accessible.",
    },
}

_DEFAULT_TRANSIT_PLAN: dict = {
    "summary": "Contact the clinic directly for directions. NYC Transit (511) can provide a custom trip plan.",
    "subway_lines": [],
    "destination_stop": "Contact clinic",
    "walk_estimate": "Varies",
    "accessibility": "Call ahead to confirm accessibility accommodations.",
}

# ---------------------------------------------------------------------------
# Sliding-scale checklist (always the same)
# ---------------------------------------------------------------------------

_SLIDING_SCALE_CHECKLIST: list[str] = [
    "Government-issued photo ID (e.g., driver's license, passport, IDNYC card)",
    "Proof of address (e.g., utility bill, lease agreement, or mail dated within 90 days)",
    "Proof of income (e.g., recent pay stub, tax return, or letter from employer)",
]

# ---------------------------------------------------------------------------
# Social-needs program mapping
# ---------------------------------------------------------------------------

_SOCIAL_LINKS: dict[str, dict] = {
    "food": {
        "programs": ["SNAP (Supplemental Nutrition Assistance Program)", "NYC Food Pantry Finder"],
        "description": "Apply for SNAP benefits at nyc.gov/accessnyc. Find nearby food pantries at foodpantries.org.",
        "phone": "311",
    },
    "housing": {
        "programs": ["NYC Housing Connect", "NYC Department of Homeless Services shelters"],
        "description": "Apply for affordable housing at housingconnect.nyc.gov. Emergency shelter: call 311 anytime.",
        "phone": "311",
    },
    "transportation": {
        "programs": ["NYC MetroCard Reduced Fare Program", "MTA Access-A-Ride (paratransit)"],
        "description": "Apply for Reduced Fare MetroCard at mta.info/reduced-fare. Access-A-Ride for people with disabilities: 877-337-2017.",
        "phone": "877-337-2017",
    },
    "childcare": {
        "programs": ["NYC ACS Child Care Vouchers", "Early Learn NYC"],
        "description": "Apply for subsidised childcare through NYC Administration for Children's Services at nyc.gov/acs. Early Learn NYC centers available across all boroughs.",
        "phone": "311",
    },
}

# ---------------------------------------------------------------------------
# Bilingual section headers for the intake packet
# ---------------------------------------------------------------------------

_SECTION_HEADERS: dict[str, dict[str, str]] = {
    "name":                {"English": "Patient Name",           "Spanish": "Nombre del paciente",        "Chinese": "患者姓名",         "Arabic": "اسم المريض"},
    "care_need":           {"English": "Care Need",              "Spanish": "Necesidad de atención",      "Chinese": "医疗需求",         "Arabic": "الاحتياج الصحي"},
    "insurance":           {"English": "Insurance",              "Spanish": "Seguro médico",               "Chinese": "保险类型",         "Arabic": "التأمين الصحي"},
    "borough":             {"English": "Borough",                "Spanish": "Municipio",                   "Chinese": "区域",            "Arabic": "المنطقة"},
    "social_needs":        {"English": "Social Needs",           "Spanish": "Necesidades sociales",       "Chinese": "社会需求",         "Arabic": "الاحتياجات الاجتماعية"},
    "clinic_recommendation": {"English": "Clinic Recommendation", "Spanish": "Clínica recomendada",       "Chinese": "推荐诊所",         "Arabic": "توصية بالعيادة"},
    "transit_plan":        {"English": "How to Get There",       "Spanish": "Cómo llegar",                "Chinese": "交通指南",         "Arabic": "كيفية الوصول"},
    "disclaimer":          {"English": "Disclaimer",             "Spanish": "Aviso importante",           "Chinese": "免责声明",         "Arabic": "إخلاء المسؤولية"},
}


def _bilingual_header(section: str, language: str) -> str:
    """Return 'Native Label / English Label' for the given section."""
    headers = _SECTION_HEADERS.get(section, {})
    native = headers.get(language, headers.get("English", section))
    english = headers.get("English", section)
    if native == english:
        return english
    return f"{native} / {english}"


# ---------------------------------------------------------------------------
# Main agent function
# ---------------------------------------------------------------------------

def run_transit(state: CareBridgeState) -> CareBridgeState:
    """
    Agent 4 — Transit & Social-Needs Coordinator.

    Populates: transit_plan, social_links, sliding_scale_checklist,
               intake_packet, agent_reasoning["transit"].
    """
    lang = state.detected_language or "English"
    borough = state.borough or ""
    top_clinic = state.matched_clinics[0] if state.matched_clinics else {}

    # 1. Transit plan — prefer the clinic's own directions, fall back to borough default
    clinic_transit = top_clinic.get("transit")
    if clinic_transit:
        state.transit_plan = clinic_transit
    else:
        state.transit_plan = _TRANSIT_PLANS.get(borough, _DEFAULT_TRANSIT_PLAN)

    # 2. Social needs mapping
    state.social_links = {
        need: _SOCIAL_LINKS[need]
        for need in state.social_needs
        if need in _SOCIAL_LINKS
    }

    # 3. Sliding-scale checklist
    state.sliding_scale_checklist = list(_SLIDING_SCALE_CHECKLIST)

    # 4. Intake packet
    clinic_name = top_clinic.get("name", "To be determined")
    clinic_address = top_clinic.get("address", "")
    clinic_phone = top_clinic.get("phone", "")

    state.intake_packet = {
        _bilingual_header("care_need", lang): state.care_need or "Not specified",
        _bilingual_header("insurance", lang): state.insurance or "Not specified",
        _bilingual_header("borough", lang): borough or "Not specified",
        _bilingual_header("social_needs", lang): (
            ", ".join(state.social_needs) if state.social_needs else "None identified"
        ),
        _bilingual_header("clinic_recommendation", lang): (
            f"{clinic_name} | {clinic_address} | Phone: {clinic_phone}"
            if clinic_name != "To be determined"
            else "To be determined"
        ),
        _bilingual_header("transit_plan", lang): state.transit_plan.get("summary", ""),
        _bilingual_header("disclaimer", lang): (
            "Prototype with synthetic data. Not medical advice. "
            "In an emergency, call 911."
        ),
    }

    # 5. Reasoning
    state.agent_reasoning["transit"] = (
        f"Transit plan generated for borough '{borough}': "
        f"{state.transit_plan.get('summary', 'N/A')} "
        f"Social needs addressed: {list(state.social_links.keys()) or 'none'}. "
        f"Sliding-scale checklist: {len(state.sliding_scale_checklist)} items. "
        f"Intake packet assembled with {len(state.intake_packet)} sections "
        f"in {lang}/English bilingual format."
    )

    return state
