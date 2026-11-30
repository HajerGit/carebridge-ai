# CareBridge AI — Implementation Plan

## Top-Level Overview

**Goal:** Build a working Python + Streamlit prototype called CareBridge AI — a multilingual community care and social-needs navigator for underserved patients in New York City.

**Scope:** End-to-end prototype, greenfield repo. No existing code to integrate. All data is synthetic. No API keys required to run; watsonx.ai (IBM Granite) is an optional enhancement activated only when credentials are present in environment variables.

**Approach:** Build sequentially from the inside out — shared state → agents (innermost logic) → Streamlit UI → data files → tests → documentation. Each sub-task produces independently verifiable outputs.

**Key constraints:**
- No real patient data; all names/addresses/clinics are fabricated.
- Must run fully offline / without credentials (rule-based fallback required for every agent).
- Target deployment: Streamlit Community Cloud (free tier), so no persistent server state.
- Disclaimer banner ("Prototype with synthetic data. Not medical advice. In an emergency, call 911.") must appear on every page.

---

## File Map

```
carebridge-ai/
├── app.py                      # Streamlit entry point, UI orchestration
├── state.py                    # Shared JSON state dataclass / helpers
├── watsonx_client.py           # Optional IBM Granite wrapper
├── agents/
│   ├── __init__.py
│   ├── intake.py               # Agent 1 — Intake & Language Interpreter
│   ├── red_flag.py             # Agent 2 — Red-Flag Gatekeeper
│   ├── matcher.py              # Agent 3 — Clinic & Coverage Matcher
│   └── transit.py              # Agent 4 — Transit & Social-Needs Coordinator
├── data/
│   ├── clinics.json            # 15 synthetic FQHCs
│   └── test_cases.json         # 50 synthetic test cases
├── tests/
│   └── run_tests.py            # Test harness
├── requirements.txt
└── README.md
```

---

## Sub-Tasks

---

### Sub-Task 1 — Shared State Object (`state.py`)

**Status:** [ ] pending

**Intent:**
Define the single JSON-serialisable state object that all four agents read and write. Having this in place first ensures every subsequent agent is built to the same interface contract.

**Expected Outcomes:**
- `state.py` exists and exports a `CareBridgeState` dataclass (or typed dict) with all fields that agents will populate.
- A `new_state()` factory function returns a fresh, empty state.
- The state can be serialised to/from a plain Python dict (for the "Behind the scenes" JSON panel in the UI).

**Fields to include:**

| Field | Type | Populated by |
|---|---|---|
| `raw_input` | str | UI |
| `detected_language` | str | Agent 1 |
| `care_need` | str | Agent 1 |
| `insurance` | str | Agent 1 |
| `borough` | str | Agent 1 |
| `social_needs` | list[str] | Agent 1 |
| `red_flag_triggered` | bool | Agent 2 |
| `red_flag_terms` | list[str] | Agent 2 |
| `matched_clinics` | list[dict] | Agent 3 |
| `best_confidence` | float | Agent 3 |
| `human_handoff` | bool | Agent 2 or 3 |
| `handoff_reason` | str | Agent 2 or 3 |
| `transit_plan` | dict | Agent 4 |
| `social_links` | dict | Agent 4 |
| `sliding_scale_checklist` | list[str] | Agent 4 |
| `intake_packet` | dict | Agent 4 |
| `agent_reasoning` | dict[str, str] | All agents (visible reasoning) |

**Todo List:**
1. Create `state.py` defining `CareBridgeState` as a Python dataclass with all fields above and sensible defaults.
2. Add `new_state(raw_input: str) -> CareBridgeState` factory.
3. Add `state_to_dict(state) -> dict` and `dict_to_state(d) -> CareBridgeState` helpers for the JSON panel.

**Relevant Context:** No dependencies yet — this is the foundation.

---

### Sub-Task 2 — Optional watsonx.ai Client (`watsonx_client.py`)

**Status:** [ ] pending

**Intent:**
Wrap the IBM Granite model call so agents can optionally use it for richer NLU. If credentials (`WATSONX_API_KEY`, `WATSONX_PROJECT_ID`, `WATSONX_URL`) are absent, every call must silently return `None` so the rule-based fallback in each agent activates. This isolation means the rest of the codebase never breaks without credentials.

**Expected Outcomes:**
- `watsonx_client.py` exports a single `query_granite(prompt: str) -> str | None` function.
- When env vars are missing, the function returns `None` immediately without raising.
- When env vars are present, it calls `ibm-watsonx-ai` SDK with model `ibm/granite-3-3-8b-instruct`.
- A module-level `WATSONX_AVAILABLE: bool` flag is exported so the UI can show a status badge.

**Todo List:**
1. Create `watsonx_client.py`.
2. At module load, attempt to import `ibm_watsonx_ai` and read env vars; set `WATSONX_AVAILABLE = True/False`.
3. Implement `query_granite(prompt)`: if not available, return `None`; otherwise call the SDK and return the text response string.
4. Wrap the SDK call in a try/except so a credential error at runtime also returns `None` gracefully.

**Relevant Context:** `state.py` (Sub-Task 1) has no dependency on this module. Agents import it and check the return value.

---

### Sub-Task 3 — Synthetic Data Files (`data/`)

**Status:** [ ] pending

**Intent:**
Create the two JSON data files the app uses. All data is fabricated — no real clinic addresses, no real patient records. These files are the only "database" the prototype has.

**Expected Outcomes:**
- `data/clinics.json` — array of exactly 15 objects, each with the fields below, covering all 5 NYC boroughs, all care need types, varied insurance acceptance, languages, sliding scale, and hours.
- `data/test_cases.json` — array of exactly 50 objects covering all 4 languages, all care needs, all insurance types, at least 10 emergency/red-flag inputs (must trigger escalation), at least 5 vague inputs (must trigger human handoff), and expected outcome fields for the test harness.

**Clinic object schema:**
```json
{
  "id": "chc_01",
  "name": "Sample Health Center — Brooklyn North",
  "borough": "Brooklyn",
  "address": "123 Synthetic St, Brooklyn, NY 11201",
  "services": ["prenatal", "primary_care", "pediatrics"],
  "insurance_accepted": ["Medicaid", "Medicare", "uninsured"],
  "languages": ["English", "Spanish"],
  "sliding_scale": true,
  "hours": "Mon–Fri 8 am–6 pm",
  "phone": "555-0101",
  "source_label": "HRSA directory, sample data"
}
```

**Test case object schema:**
```json
{
  "id": "tc_01",
  "language": "Spanish",
  "input": "Hola, estoy embarazada...",
  "expected_red_flag": false,
  "expected_human_handoff": false,
  "expected_care_need": "prenatal",
  "expected_insurance": "Medicaid",
  "expected_borough": "Brooklyn"
}
```

**Todo List:**
1. Create `data/` directory and `data/clinics.json` with 15 synthetic clinic objects spanning all 5 boroughs and all service types.
2. Create `data/test_cases.json` with 50 test cases: at least 10 red-flag emergencies, 5 vague/handoff cases, and the rest covering normal care needs in all 4 languages.

**Relevant Context:** Agent 3 (`matcher.py`) loads `clinics.json`. The test harness (`run_tests.py`) loads `test_cases.json`.

---

### Sub-Task 4 — Agent 1: Intake & Language Interpreter (`agents/intake.py`)

**Status:** [ ] pending

**Intent:**
Parse free-text patient input and extract: detected language, care need, insurance type, borough, and social needs. This agent gates all downstream agents — if it cannot extract a **borough** or a **care need**, it sets `human_handoff = True` with a reason explaining what was missing (borough, care need, or both). This is in addition to the matcher's 85% confidence threshold.

**Expected Outcomes:**
- `agents/intake.py` exports `run_intake(state: CareBridgeState) -> CareBridgeState`.
- Detects language (English / Spanish / Chinese / Arabic) via keyword/character-set heuristics; falls back to English.
- Extracts care need from keywords in all 4 languages (prenatal, primary care, pediatrics, dental, mental health).
- Extracts insurance (Medicaid, Medicare, uninsured, private) from keywords in all 4 languages.
- Extracts NYC borough from keywords in all 4 languages.
- Extracts social needs (food, housing, transportation, childcare) from keywords in all 4 languages.
- If watsonx is available (`WATSONX_AVAILABLE`), builds a structured extraction prompt and parses the JSON response; falls back to rules if the response is malformed.
- Populates `state.agent_reasoning["intake"]` with a human-readable explanation of what was found and how.

**Rule-based keyword tables (minimum coverage):**

| Dimension | English | Spanish | Chinese | Arabic |
|---|---|---|---|---|
| prenatal | pregnant, prenatal, maternity | embarazada, prenatal | 孕妇, 产前 | حامل, رعاية ما قبل الولادة |
| chest pain | chest pain, chest tightness | dolor en el pecho | 胸痛 | ألم في الصدر |
| Medicaid | medicaid | medicaid | 医疗补助 | ميديكيد |
| Brooklyn | brooklyn | brooklyn | 布鲁克林 | بروكلين |

(Full tables in code; examples above for illustration.)

**Todo List:**
1. Create `agents/__init__.py` (empty).
2. Create `agents/intake.py` with keyword lookup tables for all 4 languages covering all extraction dimensions.
3. Implement language detection logic (Chinese character range, Arabic character range, Spanish/English word lists).
4. Implement `run_intake()`: extract all fields, write to state, write reasoning.
5. Add optional watsonx path: build a prompt requesting JSON output with the extraction fields; parse and merge; fall back to rules on failure.

**Relevant Context:** Imports `state.py` (Sub-Task 1) and `watsonx_client.py` (Sub-Task 2). No dependency on other agents.

---

### Sub-Task 5 — Agent 2: Red-Flag Gatekeeper (`agents/red_flag.py`)

**Status:** [ ] pending

**Intent:**
Scan the raw input for emergency symptoms in all 4 languages. If any are found, set `red_flag_triggered = True`, `human_handoff = True`, record the matched terms, and return immediately — the UI will render the emergency screen and skip Agents 3 and 4.

**Expected Outcomes:**
- `agents/red_flag.py` exports `run_red_flag(state: CareBridgeState) -> CareBridgeState`.
- Keyword table covers all 4 languages for: chest pain, difficulty breathing, heavy bleeding, stroke signs (sudden face droop, arm weakness, speech), suicidal thoughts, severe pain in pregnancy.
- Returns immediately after the first match — does not need to find all flags.
- Populates `state.agent_reasoning["red_flag"]` with which terms triggered the flag.
- If no flag found, reasoning states "No emergency symptoms detected."

**Todo List:**
1. Create `agents/red_flag.py` with multilingual emergency keyword tables.
2. Implement `run_red_flag()`: iterate over keywords, set state fields on first match.
3. Write reasoning in both the patient language and English (for the visible reasoning panel).

**Relevant Context:** Runs immediately after Agent 1. If `red_flag_triggered` is True, the UI must skip Agents 3 and 4 entirely and show the emergency screen.

---

### Sub-Task 6 — Agent 3: Clinic & Coverage Matcher (`agents/matcher.py`)

**Status:** [ ] pending

**Intent:**
Load the synthetic clinic list and score each clinic against the patient's extracted needs. Return the top 3 matches with confidence scores. If the best score is below 85%, trigger human handoff instead of guessing.

**Expected Outcomes:**
- `agents/matcher.py` exports `run_matcher(state: CareBridgeState) -> CareBridgeState`.
- Loads `data/clinics.json` at import time (or lazily) — no network calls.
- Scoring logic (rule-based, additive weights):
  - Borough match: +40 points
  - Care need in `services`: +30 points
  - Insurance in `insurance_accepted` (or `sliding_scale` for uninsured): +20 points
  - Language match: +10 points
- Normalises to 0–100%. Sorts descending, returns top 3 as list of dicts with `confidence` field added.
- If `best_confidence < 85` (strict — 84 or lower triggers handoff), sets `human_handoff = True` and `handoff_reason`.
- Each returned clinic dict retains `source_label` from the JSON.
- If watsonx available, can re-rank or narrate the match; falls back to rule-based scores.
- Populates `state.agent_reasoning["matcher"]`.

**Todo List:**
1. Create `agents/matcher.py`.
2. Implement clinic loading from `data/clinics.json`.
3. Implement additive scoring function.
4. Implement `run_matcher()`: score all 15 clinics, sort, slice top 3, check threshold.
5. Add optional watsonx re-ranking/narration path.
6. Write reasoning log.

**Relevant Context:** Depends on `state.py` (Sub-Task 1) and `data/clinics.json` (Sub-Task 3). Only runs if `red_flag_triggered` is False.

---

### Sub-Task 7 — Agent 4: Transit & Social-Needs Coordinator (`agents/transit.py`)

**Status:** [ ] pending

**Intent:**
Produce three outputs: (1) a sample public-transit plan to the top-matched clinic, (2) a sliding-scale fee document checklist, and (3) a mapping of each social need to a type of assistance program. Also assemble the final intake packet with bilingual headings.

**Expected Outcomes:**
- `agents/transit.py` exports `run_transit(state: CareBridgeState) -> CareBridgeState`.
- Transit plan is synthetic/sample (e.g., "Take the 2/3 train to Borough Hall, then walk 5 minutes") — no live API needed. Keyed to clinic borough.
- Sliding-scale checklist is always: photo ID, proof of address, proof of income.
- Social-needs mapping covers: food → SNAP + food pantries; housing → NYC Housing Connect + local shelters; transportation → MetroCard assistance + Access-A-Ride; childcare → NYC ACS childcare vouchers.
- Intake packet is a dict with section keys in both the patient's language and English (name, care need, insurance, borough, social needs, clinic recommendation, transit plan).
- Populates `state.agent_reasoning["transit"]`.

**Todo List:**
1. Create `agents/transit.py`.
2. Implement synthetic transit plan lookup by borough (simple dict mapping).
3. Implement social-needs-to-program mapping.
4. Implement intake packet assembly with bilingual section headers (use a small header translation table for the 4 languages).
5. Implement `run_transit()`: call the three helpers, write to state.

**Relevant Context:** Depends on `state.py` (Sub-Task 1). Only runs after Agent 3 and only if no handoff was triggered.

---

### Sub-Task 8 — Streamlit UI (`app.py`)

**Status:** [ ] pending

**Intent:**
Wire all agents together in a clean, accessible Streamlit interface. Two screens: Home (input + example buttons) and Results (agent steps, clinic cards, transit plan, checklist, intake packet). Every page shows the disclaimer banner.

**Expected Outcomes:**
- `app.py` runs with `streamlit run app.py` with no errors.
- **Home screen:** Text input box, 3 example buttons pre-filling the input:
  - **(a)** `"Hola, estoy embarazada y necesito atención prenatal cerca de mí en Brooklyn. Tengo Medicaid."` — Spanish prenatal
  - **(b)** `"También tengo dolor en el pecho."` — red-flag chest pain, must trigger nurse handoff
  - **(c)** `"I don't feel good and I need help with something."` — vague request, must trigger human handoff via Agent 1 missing-fields path
- **Disclaimer banner** visible on every page (use `st.warning` or a styled `st.markdown` block).
- **Orchestration:** On submit, runs Agents 1 → 2 → (3 → 4 if no handoff/flag). State is passed through each agent.
- **Emergency screen:** If `red_flag_triggered`, shows a full-width red alert with "Call 911" and "Connecting you to a live nurse" — no clinic results rendered.
- **Human-handoff screen:** If `human_handoff` and not red flag, shows "A care navigator will follow up with you" message.
- **Results screen:** Four expandable steps showing agent reasoning, then clinic cards (name, borough, services, insurance, confidence %), transit plan, checklist, intake packet rendered as a formatted block.
- **Visible reasoning panel:** Each agent's `agent_reasoning` entry shown in a collapsible `st.expander`.
- **Behind the scenes panel:** `st.expander("Behind the scenes — raw state")` shows `st.json(state_to_dict(state))`.
- **watsonx badge:** Small sidebar indicator showing "IBM Granite: Connected" or "IBM Granite: Offline (rule-based mode)".
- Accessibility: use proper heading levels (`st.header`, `st.subheader`), never rely on color alone (icons + text for status), high-contrast text.

**Todo List:**
1. Create `app.py`.
2. Implement page config (title, wide layout, accessibility meta).
3. Implement disclaimer banner helper.
4. Build Home screen with text input and 3 pre-fill buttons.
5. Implement orchestration logic: instantiate state, run agents in order with early-exit on flag/handoff.
6. Build emergency screen component.
7. Build human-handoff screen component.
8. Build Results screen: agent step expanders, clinic cards, transit section, checklist, intake packet.
9. Build "Behind the scenes" JSON panel.
10. Add watsonx sidebar badge.

**Relevant Context:** Imports all agents, `state.py`, `watsonx_client.py`. All other sub-tasks must be complete before this one is fully testable.

---

### Sub-Task 9 — Test Harness (`tests/run_tests.py`)

**Status:** [ ] pending

**Intent:**
Run all 50 synthetic test cases headlessly (no browser) and report three metrics: red flags escalated (target 100% of red-flag cases), cases matched correctly, and cases sent to human handoff. Exit with a non-zero code if the red-flag target is missed.

**Expected Outcomes:**
- `tests/run_tests.py` runs with `python tests/run_tests.py` and prints a results table.
- Loads `data/test_cases.json`.
- For each case: creates a fresh state, runs Agents 1–4 (or exits early on flag/handoff), compares actual vs expected fields.
- Prints summary: total cases, red flags escalated (n/N, %), matched correctly (n/N), human handoffs (n/N).
- Exits with code 1 if any expected red flag was NOT escalated (safety-critical regression).

**Todo List:**
1. Create `tests/run_tests.py`.
2. Implement case runner loop: load JSON, iterate, run agents, compare.
3. Implement comparison logic for each expected field.
4. Print formatted summary table.
5. Add `sys.exit(1)` guard for missed red flags.

**Relevant Context:** Imports all agents and `state.py`. Depends on `data/test_cases.json` (Sub-Task 3).

---

### Sub-Task 10 — Project Scaffolding (`requirements.txt`, `README.md`)

**Status:** [ ] pending

**Intent:**
Provide the dependency list and documentation needed to run, deploy, and understand the prototype.

**Expected Outcomes:**
- `requirements.txt` lists all Python dependencies with pinned or minimum versions: `streamlit`, `ibm-watsonx-ai` (optional, for the SDK), and any others used.
- `README.md` covers: what it is, how to run locally (`pip install -r requirements.txt && streamlit run app.py`), how to enable watsonx (env vars), deployment to Streamlit Community Cloud, disclaimer, and file structure.

**Todo List:**
1. Create `requirements.txt` with `streamlit>=1.35.0` and `ibm-watsonx-ai>=1.0.0` (marked optional in a comment).
2. Create `README.md` with sections: Overview, Quick Start, Enabling IBM Granite (watsonx), Deployment, File Structure, Disclaimer.

**Relevant Context:** No code dependencies — can be written at any point, but finalise after all other sub-tasks to reflect accurate dependency list.

---

## Execution Order

```
Sub-Task 1  →  state.py               (foundation — no deps)
Sub-Task 2  →  watsonx_client.py      (independent utility)
Sub-Task 3  →  data files             (independent data)
Sub-Task 4  →  agents/intake.py       (depends on 1, 2)
Sub-Task 5  →  agents/red_flag.py     (depends on 1)
Sub-Task 6  →  agents/matcher.py      (depends on 1, 3)
Sub-Task 7  →  agents/transit.py      (depends on 1)
Sub-Task 8  →  app.py                 (depends on 1-7)
Sub-Task 9  →  tests/run_tests.py     (depends on 1-7, 3)
Sub-Task 10 →  requirements.txt + README.md   (finalise last)
```

---

## Non-Goals

- No real FQHC directory integration (HRSA API, 211, etc.).
- No real transit routing (MTA, Google Maps, etc.).
- No authentication, user accounts, or session persistence.
- No production security hardening.
- No real-time nurse handoff integration — the button is UI-only.
- No mobile-native app (web only via Streamlit).
