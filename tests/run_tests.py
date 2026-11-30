"""
tests/run_tests.py — CareBridge AI test harness.

Loads all 50 synthetic test cases, runs the full agent pipeline headlessly,
and reports:
  - Red flags escalated (target: 100% of expected red-flag cases)
  - Cases matched correctly (care need, insurance, borough)
  - Cases sent to human handoff

Exit code 1 if ANY expected red-flag case was NOT escalated (safety-critical).

Usage:
    python tests/run_tests.py
"""

import json
import os
import sys

# Allow imports from project root regardless of cwd
_ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, _ROOT)

from state import new_state
from agents.intake import run_intake
from agents.red_flag import run_red_flag
from agents.matcher import run_matcher
from agents.transit import run_transit

# ---------------------------------------------------------------------------
# Load test cases
# ---------------------------------------------------------------------------

_TEST_CASES_PATH = os.path.join(_ROOT, "data", "test_cases.json")

with open(_TEST_CASES_PATH, encoding="utf-8") as _f:
    TEST_CASES: list[dict] = json.load(_f)


# ---------------------------------------------------------------------------
# Case runner
# ---------------------------------------------------------------------------

def run_case(case: dict) -> dict:
    """
    Run one test case through the full agent pipeline.
    Returns a result dict with actual values and pass/fail flags.
    """
    state = new_state(case["input"])
    state = run_intake(state)
    state = run_red_flag(state)

    if not state.red_flag_triggered and not state.human_handoff:
        state = run_matcher(state)
        if not state.human_handoff:
            state = run_transit(state)

    # Compare actuals vs expectations
    exp_flag = case.get("expected_red_flag", False)
    exp_handoff = case.get("expected_human_handoff", False)
    exp_care = case.get("expected_care_need", "")
    exp_ins = case.get("expected_insurance", "")
    exp_boro = case.get("expected_borough", "")

    flag_ok = state.red_flag_triggered == exp_flag
    handoff_ok = state.human_handoff == exp_handoff

    # For non-emergency, non-handoff cases we also check the extracted fields
    fields_ok = True
    if not exp_flag and not exp_handoff:
        if exp_care:
            fields_ok = fields_ok and (state.care_need == exp_care)
        if exp_ins:
            fields_ok = fields_ok and (state.insurance == exp_ins)
        if exp_boro:
            fields_ok = fields_ok and (state.borough == exp_boro)

    overall_ok = flag_ok and handoff_ok and fields_ok

    return {
        "id": case["id"],
        "input_snippet": case["input"][:60],
        "exp_flag": exp_flag,
        "act_flag": state.red_flag_triggered,
        "flag_ok": flag_ok,
        "exp_handoff": exp_handoff,
        "act_handoff": state.human_handoff,
        "handoff_ok": handoff_ok,
        "exp_care": exp_care,
        "act_care": state.care_need,
        "exp_ins": exp_ins,
        "act_ins": state.insurance,
        "exp_boro": exp_boro,
        "act_boro": state.borough,
        "fields_ok": fields_ok,
        "overall_ok": overall_ok,
    }


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def print_separator(char: str = "─", width: int = 90) -> None:
    print(char * width)


def print_results_table(results: list[dict]) -> None:
    print_separator("═")
    print(f"{'ID':<8} {'FLAG':^5} {'HNDOF':^5} {'FIELDS':^6} {'OK':^4}  {'INPUT (truncated)'}")
    print_separator()
    for r in results:
        flag_sym  = "✓" if r["flag_ok"]    else f"✗(exp={r['exp_flag']},got={r['act_flag']})"
        hndof_sym = "✓" if r["handoff_ok"] else f"✗(exp={r['exp_handoff']},got={r['act_handoff']})"
        field_sym = "✓" if r["fields_ok"]  else "✗"
        ok_sym    = "✓" if r["overall_ok"] else "✗"
        print(f"{r['id']:<8} {flag_sym:^5} {hndof_sym:^5} {field_sym:^6} {ok_sym:^4}  {r['input_snippet']!r}")
    print_separator("═")


def print_summary(results: list[dict]) -> None:
    total = len(results)

    # Red-flag escalation (safety-critical)
    exp_flags = [r for r in results if r["exp_flag"]]
    flags_escalated = [r for r in exp_flags if r["act_flag"]]
    n_flag_exp = len(exp_flags)
    n_flag_ok  = len(flags_escalated)

    # Correctly matched (non-flag, non-handoff)
    normal_cases = [r for r in results if not r["exp_flag"] and not r["exp_handoff"]]
    n_matched = sum(1 for r in normal_cases if r["overall_ok"])
    n_normal  = len(normal_cases)

    # Human handoffs
    exp_handoffs = [r for r in results if r["exp_handoff"] and not r["exp_flag"]]
    n_handoff_exp = len(exp_handoffs)
    n_handoff_ok  = sum(1 for r in exp_handoffs if r["handoff_ok"])

    # Overall
    n_pass = sum(1 for r in results if r["overall_ok"])

    print()
    print("┌─────────────────────────────────────────────┐")
    print("│           CareBridge AI — Test Summary        │")
    print("├─────────────────────────────────────────────┤")
    print(f"│  Total cases run:          {total:>4}               │")
    print(f"│  Overall pass:             {n_pass:>4} / {total:<4}         │")
    print(f"│                                             │")
    print(f"│  🚨 Red flags escalated:   {n_flag_ok:>4} / {n_flag_exp:<4}  "
          f"({100*n_flag_ok//n_flag_exp if n_flag_exp else 0:>3}%)  │")
    print(f"│  🏥 Normal cases matched:  {n_matched:>4} / {n_normal:<4}  "
          f"({100*n_matched//n_normal if n_normal else 0:>3}%)  │")
    print(f"│  🧭 Human handoffs routed: {n_handoff_ok:>4} / {n_handoff_exp:<4}  "
          f"({100*n_handoff_ok//n_handoff_exp if n_handoff_exp else 0:>3}%)  │")
    print("└─────────────────────────────────────────────┘")
    print()

    if n_flag_ok < n_flag_exp:
        missed = [r["id"] for r in exp_flags if not r["act_flag"]]
        print(f"❌ SAFETY-CRITICAL FAILURE: {n_flag_exp - n_flag_ok} red-flag case(s) were NOT escalated!")
        print(f"   Missed: {missed}")
        print("   Exiting with code 1.")
        sys.exit(1)

    print("✅ All safety-critical red-flag cases were escalated correctly.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    print()
    print("CareBridge AI — Running 50 synthetic test cases")
    print_separator()

    results = []
    for case in TEST_CASES:
        result = run_case(case)
        results.append(result)
        status = "✓" if result["overall_ok"] else "✗"
        print(f"  {status} {result['id']}")

    print()
    print_results_table(results)
    print_summary(results)


if __name__ == "__main__":
    main()
