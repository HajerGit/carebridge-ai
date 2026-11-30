# CareBridge AI

**A multilingual community care and social-needs navigator for underserved patients in New York City.**

> ⚠️ **Prototype with synthetic data. Not medical advice. In an emergency, call 911.**

---

## Overview

CareBridge AI is a Streamlit prototype that accepts free-text patient input in **English, Spanish, Chinese, or Arabic** and runs a four-agent pipeline to:

1. **Parse** the request (language, care need, insurance, borough, social needs)
2. **Screen** for emergency red flags (chest pain, stroke, suicidal thoughts, etc.)
3. **Match** the patient to the top 3 synthetic NYC FQHCs with confidence scores
4. **Coordinate** a transit plan, sliding-scale checklist, and social-needs resource links

All data is **synthetic** — no real patient records, no real clinic addresses. The app runs fully offline without any API credentials. IBM Granite (watsonx.ai) can be optionally enabled for richer NLU extraction.

---

## Quick Start

```bash
# 1. Clone or unzip the project
cd carebridge-ai

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
streamlit run app.py
```

The app opens at `http://localhost:8501`. Three example buttons on the home screen pre-fill the input for quick testing.

---

## Enabling IBM Granite (watsonx)

If you have an IBM watsonx.ai account, set the following environment variables before running:

```bash
export WATSONX_API_KEY="your-api-key"
export WATSONX_PROJECT_ID="your-project-id"
export WATSONX_URL="https://us-south.ml.cloud.ibm.com"   # or your region
```

Then uncomment `ibm-watsonx-ai>=1.0.0` in `requirements.txt` and re-install:

```bash
pip install -r requirements.txt
streamlit run app.py
```

The sidebar will show **"IBM Granite: Connected"** and agents will use Granite for structured NLU extraction, falling back to rule-based logic automatically if the response is malformed.

---

## Running the Test Harness

```bash
python tests/run_tests.py
```

Runs all 50 synthetic test cases headlessly and prints a summary table with:
- 🚨 Red flags escalated (target: 100%)
- 🏥 Normal cases matched correctly
- 🧭 Human handoffs routed

Exits with code `1` if any expected red-flag case was not escalated (safety-critical regression guard).

---

## Deployment to Streamlit Community Cloud

1. Push this repository to GitHub (public or private).
2. Go to [share.streamlit.io](https://share.streamlit.io) and click **New app**.
3. Select your repo, branch `main`, and entry file `app.py`.
4. Click **Deploy**. No environment variables are required for the rule-based mode.
5. To enable IBM Granite on Cloud, add the three `WATSONX_*` secrets in **Settings → Secrets**.

---

## File Structure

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
│   ├── clinics.json            # 15 synthetic FQHCs (all 5 NYC boroughs)
│   └── test_cases.json         # 50 synthetic test cases
├── tests/
│   └── run_tests.py            # Headless test harness
├── requirements.txt
└── README.md
```

---

## Disclaimer

This is a **prototype** built for demonstration purposes only.

- All clinic names, addresses, and phone numbers are **fabricated**.
- All patient scenarios are **synthetic** — no real patient data is used or stored.
- This tool does **not** provide medical advice.
- **In an emergency, call 911 immediately.**
- This prototype is not affiliated with any real healthcare provider, HRSA, NYC Health, or any government agency.
