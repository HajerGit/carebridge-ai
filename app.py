"""
app.py — CareBridge AI: Streamlit entry point and UI orchestration.

Run with:  streamlit run app.py
"""

import streamlit as st

from state import new_state, state_to_dict
from agents.intake import run_intake
from agents.red_flag import run_red_flag
from agents.matcher import run_matcher
from agents.transit import run_transit
from watsonx_client import WATSONX_AVAILABLE

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="CareBridge AI — NYC Community Care Navigator",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Example inputs
# ---------------------------------------------------------------------------

EXAMPLE_A = "Hola, estoy embarazada y necesito atención prenatal cerca de mí en Brooklyn. Tengo Medicaid."
EXAMPLE_B = "También tengo dolor en el pecho."
EXAMPLE_C = "I don't feel good and I need help with something."

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def disclaimer_banner() -> None:
    """Render the mandatory disclaimer on every page."""
    st.warning(
        "⚠️ **Prototype with synthetic data. Not medical advice. "
        "In an emergency, call 911.**",
        icon="⚠️",
    )


def sidebar_badge() -> None:
    """Render the watsonx availability badge in the sidebar."""
    with st.sidebar:
        st.header("CareBridge AI")
        st.caption("NYC Community Care Navigator")
        st.divider()
        if WATSONX_AVAILABLE:
            st.success("🟢 IBM Granite: Connected", icon="✅")
        else:
            st.info("🔵 IBM Granite: Offline (rule-based mode)", icon="ℹ️")
        st.divider()
        st.caption(
            "This prototype uses synthetic data and rule-based logic. "
            "No real patient information is processed."
        )
        with st.expander("About this app"):
            st.markdown(
                "**CareBridge AI** — Concept and project by **Professor Myles Bassell**, "
                "Brooklyn College. Built by **Hajer Alshame** using IBM Bob, "
                "as part of the IBM AI Experiential Learning Lab."
            )


def run_pipeline(user_input: str):
    """Run all agents in order and return the final state."""
    state = new_state(user_input)

    with st.status("Running CareBridge AI agents…", expanded=True) as status:
        st.write("🧩 Agent 1 — Intake & Language Interpreter…")
        state = run_intake(state)

        st.write("🚨 Agent 2 — Red-Flag Gatekeeper…")
        state = run_red_flag(state)

        if state.red_flag_triggered:
            status.update(label="Emergency detected!", state="error", expanded=True)
            return state

        if state.human_handoff:
            status.update(label="Routing to care navigator…", state="complete", expanded=False)
            return state

        st.write("🏥 Agent 3 — Clinic & Coverage Matcher…")
        state = run_matcher(state)

        if state.human_handoff:
            status.update(label="Routing to care navigator…", state="complete", expanded=False)
            return state

        st.write("🚌 Agent 4 — Transit & Social-Needs Coordinator…")
        state = run_transit(state)

        status.update(label="Done!", state="complete", expanded=False)

    return state


# ---------------------------------------------------------------------------
# Screen renderers
# ---------------------------------------------------------------------------

def render_emergency_screen(state) -> None:
    """Full-width emergency alert — no clinic results."""
    st.error(
        "🚨 **EMERGENCY DETECTED**\n\n"
        "Based on what you described, you may need immediate medical attention.\n\n"
        "**Please call 911 now or go to your nearest Emergency Room.**",
    )
    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            "### 📞 Call 911\nFor life-threatening emergencies in New York City."
        )
    with col2:
        st.markdown(
            "### 👩‍⚕️ Connecting you to a live nurse\n"
            "A care navigator will follow up with you as soon as possible. "
            "Please stay on the line or visit your nearest ER immediately."
        )

    if state.red_flag_terms:
        st.markdown(
            f"**Detected symptom(s):** {', '.join(state.red_flag_terms)}"
        )

    with st.expander("Agent 2 — Red-Flag Gatekeeper reasoning"):
        st.write(state.agent_reasoning.get("red_flag", ""))


def render_handoff_screen(state) -> None:
    """
    Handoff screen — missing information or low-confidence match.

    Shows a friendly clarification form pre-filled with whatever Agent 1
    already detected. Submitting the form re-runs the full pipeline with
    the confirmed values so the user gets real clinic matches.
    Any partial matches found so far are shown below as 'possible matches'.
    """
    _CARE_NEED_OPTIONS = [
        "— not sure —",
        "prenatal",
        "primary_care",
        "pediatrics",
        "dental",
        "mental_health",
    ]
    _INSURANCE_OPTIONS = [
        "— not sure —",
        "Medicaid",
        "Medicare",
        "private",
        "uninsured",
    ]
    _BOROUGH_OPTIONS = [
        "— not sure —",
        "Brooklyn",
        "Queens",
        "Manhattan",
        "Bronx",
        "Staten Island",
    ]

    st.info(
        "🔎 **We need a little more information to find the best clinic for you.**\n\n"
        "Please confirm or fill in the details below, then click **Find My Clinic**."
    )

    with st.form("clarify_form"):
        col1, col2, col3 = st.columns(3)

        # Pre-select whatever Agent 1 already detected, default to "— not sure —"
        care_default = (
            _CARE_NEED_OPTIONS.index(state.care_need)
            if state.care_need in _CARE_NEED_OPTIONS else 0
        )
        ins_default = (
            _INSURANCE_OPTIONS.index(state.insurance)
            if state.insurance in _INSURANCE_OPTIONS else 0
        )
        boro_default = (
            _BOROUGH_OPTIONS.index(state.borough)
            if state.borough in _BOROUGH_OPTIONS else 0
        )

        with col1:
            care_sel = st.selectbox(
                "Care need",
                _CARE_NEED_OPTIONS,
                index=care_default,
                format_func=lambda x: x.replace("_", " ").title() if x != "— not sure —" else x,
            )
        with col2:
            ins_sel = st.selectbox(
                "Insurance",
                _INSURANCE_OPTIONS,
                index=ins_default,
            )
        with col3:
            boro_sel = st.selectbox(
                "Borough",
                _BOROUGH_OPTIONS,
                index=boro_default,
            )

        clarify_submitted = st.form_submit_button(
            "🔍 Find My Clinic", type="primary", use_container_width=True
        )

    if clarify_submitted:
        # Build an override string that re-states what the user confirmed
        # then re-run the pipeline with those overrides injected into state
        override_care  = "" if care_sel  == "— not sure —" else care_sel
        override_ins   = "" if ins_sel   == "— not sure —" else ins_sel
        override_boro  = "" if boro_sel  == "— not sure —" else boro_sel

        # Carry over the original raw input so Agent 1 reasoning is preserved,
        # then overwrite the specific fields before the matcher runs
        from state import new_state as _new_state
        clarified = _new_state(state.raw_input)
        clarified.detected_language = state.detected_language
        clarified.care_need    = override_care  or state.care_need
        clarified.insurance    = override_ins   or state.insurance
        clarified.borough      = override_boro  or state.borough
        clarified.social_needs = state.social_needs
        clarified.agent_reasoning["intake"] = state.agent_reasoning.get("intake", "")
        clarified.agent_reasoning["red_flag"] = state.agent_reasoning.get("red_flag", "")

        # Run Agent 3 + 4 with the confirmed values
        from agents.matcher import run_matcher as _run_matcher
        from agents.transit import run_transit as _run_transit
        clarified = _run_matcher(clarified)
        if not clarified.human_handoff:
            clarified = _run_transit(clarified)
            render_results_screen(clarified)
        else:
            # Still can't match — show partial results + navigator note
            st.warning(
                f"⚠️ Still couldn't find a high-confidence match "
                f"(best: {clarified.best_confidence:.0f}%). "
                "Showing the closest options below."
            )
            if clarified.matched_clinics:
                st.subheader("🏥 Closest Matches Found")
                for i, clinic in enumerate(clarified.matched_clinics, 1):
                    render_clinic_card(clinic, i)
            _navigator_note()
        return  # don't fall through to the partial-match section below

    # ---- Before the form is submitted, show partial matches if any ----
    if state.matched_clinics:
        st.subheader("🏥 Possible matches — please confirm the details above")
        for i, clinic in enumerate(state.matched_clinics, 1):
            render_clinic_card(clinic, i)

    _navigator_note()

    # Show reasoning for debugging/transparency
    for agent_name in ("intake", "red_flag", "matcher"):
        reasoning = state.agent_reasoning.get(agent_name)
        if reasoning:
            with st.expander(f"Agent reasoning — {agent_name}"):
                st.write(reasoning)


def _navigator_note() -> None:
    """Small secondary note that a human care navigator is also available."""
    st.caption(
        "💬 A care navigator can also help — call **311** or visit a nearby health centre "
        "if you need immediate assistance."
    )


def render_clinic_card(clinic: dict, rank: int) -> None:
    """Render a single clinic as a styled card."""
    confidence = clinic.get("confidence", 0)
    if confidence >= 85:
        badge = "🟢"
    elif confidence >= 60:
        badge = "🟡"
    else:
        badge = "🔴"

    with st.container(border=True):
        st.subheader(f"{badge} #{rank} — {clinic['name']}")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Borough:** {clinic.get('borough', 'N/A')}")
            st.markdown(f"**Address:** {clinic.get('address', 'N/A')}")
            st.markdown(f"**Phone:** {clinic.get('phone', 'N/A')}")
            st.markdown(f"**Hours:** {clinic.get('hours', 'N/A')}")
        with col2:
            st.markdown(f"**Services:** {', '.join(clinic.get('services', []))}")
            st.markdown(f"**Insurance accepted:** {', '.join(clinic.get('insurance_accepted', []))}")
            st.markdown(f"**Languages:** {', '.join(clinic.get('languages', []))}")
            sliding = "✅ Yes" if clinic.get("sliding_scale") else "❌ No"
            st.markdown(f"**Sliding scale:** {sliding}")
        st.markdown(
            f"**Match confidence:** {confidence:.0f}%  —  "
            f"*Source: {clinic.get('source_label', 'N/A')}*"
        )


def render_results_screen(state) -> None:
    """Full results: agent reasoning steps, clinic cards, transit, checklist, intake packet."""
    st.header("🏥 Your CareBridge Results")

    # --- Agent reasoning steps ---
    st.subheader("🔍 Agent Processing Steps")

    agent_labels = {
        "intake":    "Agent 1 — Intake & Language Interpreter",
        "red_flag":  "Agent 2 — Red-Flag Gatekeeper",
        "matcher":   "Agent 3 — Clinic & Coverage Matcher",
        "transit":   "Agent 4 — Transit & Social-Needs Coordinator",
    }
    for key, label in agent_labels.items():
        reasoning = state.agent_reasoning.get(key)
        if reasoning:
            with st.expander(label):
                st.write(reasoning)

    st.divider()

    # --- Extracted fields summary ---
    st.subheader("📋 Extracted Patient Information")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Language", state.detected_language or "—")
    col2.metric("Care Need", (state.care_need or "—").replace("_", " ").title())
    col3.metric("Insurance", state.insurance or "—")
    col4.metric("Borough", state.borough or "—")
    if state.social_needs:
        st.markdown(f"**Social needs identified:** {', '.join(state.social_needs)}")

    st.divider()

    # --- Clinic cards ---
    st.subheader("🏥 Top Clinic Matches")
    if state.matched_clinics:
        for i, clinic in enumerate(state.matched_clinics, 1):
            render_clinic_card(clinic, i)
    else:
        st.info("No clinic matches available.")

    st.divider()

    # --- Transit plan ---
    st.subheader("🚌 Getting There")
    tp = state.transit_plan
    if tp:
        st.markdown(tp.get("summary", ""))
        col1, col2, col3 = st.columns(3)
        col1.markdown(f"**Lines:** {', '.join(tp.get('subway_lines', []))}")
        col2.markdown(f"**Stop:** {tp.get('destination_stop', 'N/A')}")
        col3.markdown(f"**Walk:** {tp.get('walk_estimate', 'N/A')}")
        st.caption(f"♿ {tp.get('accessibility', '')}")
    else:
        st.info("No transit information available.")

    st.divider()

    # --- Social needs programs ---
    if state.social_links:
        st.subheader("🤝 Community Resource Links")
        for need, info in state.social_links.items():
            with st.expander(need.title()):
                st.markdown(f"**Programs:** {', '.join(info.get('programs', []))}")
                st.markdown(info.get("description", ""))
                st.markdown(f"**Phone:** {info.get('phone', 'N/A')}")
        st.divider()

    # --- Sliding-scale checklist ---
    st.subheader("📄 Sliding-Scale Appointment Checklist")
    st.caption("Bring these documents to qualify for reduced-fee services:")
    for item in state.sliding_scale_checklist:
        st.checkbox(item, value=False, key=f"chk_{item[:30]}")

    st.divider()

    # --- Intake packet ---
    st.subheader("📦 Your Intake Packet")
    if state.intake_packet:
        for section_header, value in state.intake_packet.items():
            st.markdown(f"**{section_header}:** {value}")
    else:
        st.info("No intake packet available.")

    st.divider()

    # --- Behind the scenes JSON panel ---
    with st.expander("🔧 Behind the scenes — raw state (JSON)"):
        st.json(state_to_dict(state))


# ---------------------------------------------------------------------------
# Home screen
# ---------------------------------------------------------------------------

def _set_example(text: str) -> None:
    """on_click callback: write directly into the text_area's session-state key."""
    st.session_state["user_input_area"] = text


def render_home_screen() -> None:
    st.header("CareBridge AI")
    st.subheader("NYC Multilingual Community Care & Social-Needs Navigator")

    st.markdown(
        "Tell us what care you need in **English, Spanish, Chinese, or Arabic**. "
        "We'll match you with a clinic, check your insurance, and give you a transit plan."
    )

    # Pre-fill example buttons — on_click writes directly to the text_area key
    st.markdown("**Try an example:**")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.button(
            "🤰 Spanish prenatal (Brooklyn, Medicaid)",
            use_container_width=True,
            on_click=_set_example,
            args=(EXAMPLE_A,),
        )
    with col2:
        st.button(
            "⚠️ Chest pain (emergency escalation)",
            use_container_width=True,
            on_click=_set_example,
            args=(EXAMPLE_B,),
        )
    with col3:
        st.button(
            "❓ Vague request (human handoff)",
            use_container_width=True,
            on_click=_set_example,
            args=(EXAMPLE_C,),
        )

    user_input = st.text_area(
        label="Describe your care need:",
        height=120,
        placeholder="E.g. I am pregnant and need prenatal care in Brooklyn. I have Medicaid.",
        key="user_input_area",
    )

    submitted = st.button("🔍 Find Care", type="primary", use_container_width=True)
    return user_input, submitted


# ---------------------------------------------------------------------------
# App entry point
# ---------------------------------------------------------------------------

def main() -> None:
    sidebar_badge()
    disclaimer_banner()

    user_input, submitted = render_home_screen()

    if submitted:
        if not user_input.strip():
            st.error("Please describe your care need before submitting.")
            return

        st.divider()
        state = run_pipeline(user_input.strip())

        if state.red_flag_triggered:
            render_emergency_screen(state)
        elif state.human_handoff:
            render_handoff_screen(state)
        else:
            render_results_screen(state)


if __name__ == "__main__":
    main()
