"""
agents/intake.py — Agent 1: Intake & Language Interpreter

Parses free-text patient input and extracts:
  - detected language (English / Spanish / Chinese / Arabic)
  - care need
  - insurance type
  - NYC borough
  - social needs

If borough or care need cannot be determined, sets human_handoff = True.
"""

import json
import sys
import os

# Allow running from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from state import CareBridgeState
from watsonx_client import query_granite, WATSONX_AVAILABLE

# ---------------------------------------------------------------------------
# Keyword tables
# ---------------------------------------------------------------------------

# Language detection
_CHINESE_RANGE = ("\u4e00", "\u9fff")   # CJK Unified Ideographs
_ARABIC_RANGE = ("\u0600", "\u06ff")    # Arabic block

_SPANISH_MARKERS = [
    "estoy", "tengo", "necesito", "busco", "atención", "atencion",
    "embarazada", "prenatal", "dental", "médico", "medico", "salud",
    "mi hijo", "seguro", "también", "tambien", "dolor", "pecho",
    "pensamientos", "suicidas", "hemorragia", "ayúdenme", "ayudenme",
    "hola", "señor", "señora",
]

# Care need keywords — keyed by need name, each value is a list of lowercased tokens
_CARE_NEED_KEYWORDS: dict[str, list[str]] = {
    "prenatal": [
        # English
        "pregnant", "prenatal", "maternity", "pregnancy", "expecting",
        "antenatal",
        # Spanish
        "embarazada", "prenatal", "maternidad", "embarazo",
        "rعاية ما قبل الولادة",  # Arabic phrase will be matched separately
        # Chinese
        "孕妇", "产前", "怀孕",
        # Arabic (lowercase Arabic doesn't change, but we include here)
        "حامل", "رعاية ما قبل الولادة", "الأمومة",
    ],
    "primary_care": [
        # English
        "primary care", "primary", "general practitioner", "gp",
        "regular doctor", "checkup", "check-up", "see a doctor", "physician",
        "general doctor",
        # Spanish
        "atención primaria", "médico general", "medico general", "chequeo",
        "médico de familia", "medico de familia",
        # Chinese
        "初级保健", "初级医疗", "全科医生", "普通科", "保健服务",
        # Arabic
        "رعاية أولية", "رعاية صحية أولية", "طبيب عام", "الرعاية الأولية",
        "رعاية أسرة",
    ],
    "pediatrics": [
        # English
        "pediatric", "paediatric", "child", "children", "kid", "baby",
        "infant", "toddler", "son", "daughter",
        # Spanish
        "pediatría", "pediatria", "niño", "niña", "hijo", "hija",
        "bebé", "bebe", "infante",
        # Chinese
        "儿科", "小儿科", "孩子", "儿童", "婴儿",
        # Arabic
        "رعاية الأطفال", "طفل", "أطفال", "أطفال",
        "طب الأطفال",
    ],
    "dental": [
        # English
        "dental", "dentist", "tooth", "teeth", "oral",
        # Spanish
        "dental", "dentista", "dientes", "muela", "odontología",
        # Chinese
        "牙科", "牙医", "牙齿", "口腔",
        # Arabic
        "أسنان", "رعاية الأسنان", "طبيب الأسنان", "الأسنان",
    ],
    "mental_health": [
        # English
        "mental health", "mental", "therapy", "therapist", "counseling",
        "counselling", "psychiatry", "psychiatric", "depression", "anxiety",
        "psychological", "psychology",
        # Spanish
        "salud mental", "terapia", "terapeuta", "depresión", "depresion",
        "ansiedad", "psicología", "psicologia", "psiquiatría", "psiquiatria",
        # Chinese
        "精神健康", "心理健康", "心理治疗", "心理咨询", "精神科",
        # Arabic
        "الصحة النفسية", "صحة نفسية", "علاج نفسي", "نفسية",
        "طب النفس",
    ],
}

# Insurance keywords
_INSURANCE_KEYWORDS: dict[str, list[str]] = {
    "Medicaid": [
        "medicaid", "medical assistance",
        # Spanish
        "medicaid",
        # Chinese
        "医疗补助",
        # Arabic
        "ميديكيد",
    ],
    "Medicare": [
        "medicare",
        # Spanish
        "medicare",
        # Chinese
        "医疗保险", "medicare",
        # Arabic
        "ميديكير",
    ],
    "private": [
        "private insurance", "private", "employer insurance",
        "insurance plan", "blue cross", "aetna", "cigna", "united",
        # Spanish
        "seguro privado", "seguro de salud privado",
        # Chinese
        "私人保险", "私立保险",
        # Arabic
        "تأمين خاص",
    ],
    "uninsured": [
        "no insurance", "uninsured", "without insurance", "don't have insurance",
        "do not have insurance", "no insurance",
        # Spanish
        "no tengo seguro", "no tiene seguro", "sin seguro",
        # Chinese
        "没有保险", "无保险",
        # Arabic
        "ليس لديّ تأمين", "لا تأمين", "بدون تأمين", "ليس لدي تأمين",
    ],
}

# Borough keywords
_BOROUGH_KEYWORDS: dict[str, list[str]] = {
    "Brooklyn": [
        "brooklyn",
        # Chinese
        "布鲁克林",
        # Arabic
        "بروكلين",
    ],
    "Queens": [
        "queens", "flushing", "jackson heights", "astoria", "long island city",
        # Chinese
        "皇后区", "皇后",
        # Arabic
        "الكوينز", "كوينز",
    ],
    "Manhattan": [
        "manhattan", "new york city", "nyc", "harlem", "upper east",
        "lower east", "midtown", "downtown",
        # Chinese
        "曼哈顿",
        # Arabic
        "مانهاتن",
    ],
    "Bronx": [
        "bronx", "the bronx",
        # Chinese
        "布朗克斯", "布隆克斯",
        # Arabic
        "البرونكس", "برونكس",
    ],
    "Staten Island": [
        "staten island", "staten",
        # Chinese
        "史坦顿岛", "史泰登岛",
        # Arabic
        "ستاتن آيلاند", "ستاتن آيلند",
    ],
}

# Social needs keywords
_SOCIAL_NEED_KEYWORDS: dict[str, list[str]] = {
    "food": [
        "food", "hungry", "hunger", "meal", "snap", "food stamps", "eat",
        # Spanish
        "comida", "hambre", "alimento", "cupones de alimentos",
        # Chinese
        "食物", "食品", "粮食",
        # Arabic
        "طعام", "غذاء", "جوع",
    ],
    "housing": [
        "housing", "shelter", "homeless", "eviction", "rent", "apartment",
        # Spanish
        "vivienda", "alojamiento", "hogar", "desalojo", "alquiler",
        # Chinese
        "住房", "住所", "无家可归",
        # Arabic
        "إسكان", "مأوى", "بيت",
    ],
    "transportation": [
        "transport", "transportation", "bus", "subway", "train", "metrocard",
        "ride", "travel",
        # Spanish
        "transporte", "autobús", "metro", "tren",
        # Chinese
        "交通", "公交", "地铁",
        # Arabic
        "نقل", "مواصلات",
    ],
    "childcare": [
        "childcare", "child care", "daycare", "day care", "babysitter",
        "afterschool",
        # Spanish
        "cuidado de niños", "guardería", "cuidado infantil",
        # Chinese
        "托儿", "幼托",
        # Arabic
        "رعاية الأطفال في المنزل",
    ],
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _has_script(text: str, lo: str, hi: str) -> bool:
    """Return True if any character in text falls in Unicode range [lo, hi]."""
    return any(lo <= ch <= hi for ch in text)


def _detect_language(text: str) -> str:
    """Detect language from character set and keyword clues."""
    if _has_script(text, *_CHINESE_RANGE):
        return "Chinese"
    if _has_script(text, *_ARABIC_RANGE):
        return "Arabic"
    lower = text.lower()
    matches = sum(1 for m in _SPANISH_MARKERS if m in lower)
    if matches >= 1:
        return "Spanish"
    return "English"


def _match_keywords(text_lower: str, table: dict[str, list[str]]) -> str:
    """Return the first key whose keyword list has any match in text_lower. Empty string if none."""
    for key, keywords in table.items():
        for kw in keywords:
            if kw.lower() in text_lower:
                return key
    return ""


def _match_all_keywords(text_lower: str, table: dict[str, list[str]]) -> list[str]:
    """Return all keys whose keyword list has any match in text_lower."""
    found = []
    for key, keywords in table.items():
        for kw in keywords:
            if kw.lower() in text_lower:
                found.append(key)
                break
    return found


# ---------------------------------------------------------------------------
# Optional watsonx extraction
# ---------------------------------------------------------------------------

_WATSONX_PROMPT_TEMPLATE = """You are a clinical intake assistant. Extract structured information from the patient's message below and return ONLY a JSON object — no prose, no markdown, no extra text.

Patient message: {input}

Return exactly this JSON structure:
{{
  "care_need": "<prenatal|primary_care|pediatrics|dental|mental_health|unknown>",
  "insurance": "<Medicaid|Medicare|private|uninsured|unknown>",
  "borough": "<Brooklyn|Queens|Manhattan|Bronx|Staten Island|unknown>",
  "social_needs": ["<food|housing|transportation|childcare>"]
}}
"""


def _try_watsonx_extraction(raw_input: str) -> dict | None:
    """
    Ask IBM Granite to extract fields. Returns a parsed dict or None on failure.
    Falls back to rules if the response cannot be parsed as JSON.
    """
    if not WATSONX_AVAILABLE:
        return None
    prompt = _WATSONX_PROMPT_TEMPLATE.format(input=raw_input)
    response = query_granite(prompt)
    if not response:
        return None
    # Strip any markdown fences before parsing
    cleaned = response.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        cleaned = "\n".join(
            line for line in lines
            if not line.strip().startswith("```")
        )
    try:
        return json.loads(cleaned)
    except (json.JSONDecodeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# Main agent function
# ---------------------------------------------------------------------------

def run_intake(state: CareBridgeState) -> CareBridgeState:
    """
    Agent 1 — Intake & Language Interpreter.

    Populates: detected_language, care_need, insurance, borough,
                social_needs, human_handoff (if missing fields), agent_reasoning["intake"].
    """
    raw = state.raw_input
    lower = raw.lower()

    # --- Language detection ---
    lang = _detect_language(raw)
    state.detected_language = lang

    # --- Rule-based extraction (always run first) ---
    care_need_rule = _match_keywords(lower, _CARE_NEED_KEYWORDS)
    insurance_rule = _match_keywords(lower, _INSURANCE_KEYWORDS)
    borough_rule = _match_keywords(lower, _BOROUGH_KEYWORDS)
    social_needs_rule = _match_all_keywords(lower, _SOCIAL_NEED_KEYWORDS)

    # --- Optional watsonx extraction ---
    wx_result = _try_watsonx_extraction(raw)

    if wx_result:
        # Merge: watsonx wins if it found something, else fall back to rules
        def _pick(wx_val: str, rule_val: str) -> str:
            return wx_val if wx_val and wx_val.lower() != "unknown" else rule_val

        state.care_need = _pick(wx_result.get("care_need", ""), care_need_rule)
        state.insurance = _pick(wx_result.get("insurance", ""), insurance_rule)
        state.borough = _pick(wx_result.get("borough", ""), borough_rule)
        wx_social = [
            s for s in wx_result.get("social_needs", [])
            if s in _SOCIAL_NEED_KEYWORDS
        ]
        state.social_needs = wx_social if wx_social else social_needs_rule
        source = "IBM Granite (watsonx) with rule-based fallback"
    else:
        state.care_need = care_need_rule
        state.insurance = insurance_rule
        state.borough = borough_rule
        state.social_needs = social_needs_rule
        source = "rule-based keyword matching"

    # --- Missing-field handoff ---
    missing = []
    if not state.care_need:
        missing.append("care need")
    if not state.borough:
        missing.append("borough")

    if missing:
        state.human_handoff = True
        state.handoff_reason = (
            f"Could not determine {' and '.join(missing)} from the input. "
            "A care navigator will follow up to gather more information."
        )

    # --- Reasoning ---
    reasoning_parts = [
        f"Language detected: {lang} (via character-set and keyword heuristics).",
        f"Extraction method: {source}.",
        f"Care need: '{state.care_need or 'not found'}'.",
        f"Insurance: '{state.insurance or 'not found'}'.",
        f"Borough: '{state.borough or 'not found'}'.",
        f"Social needs: {state.social_needs or 'none detected'}.",
    ]
    if missing:
        reasoning_parts.append(
            f"⚠️ Missing fields: {', '.join(missing)}. Setting human_handoff=True."
        )
    state.agent_reasoning["intake"] = " ".join(reasoning_parts)

    return state
