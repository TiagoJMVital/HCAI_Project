"""Final read-only Streamlit interface for HCAI evaluation and demo runs."""
from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "src")]

from calendar_view import (comparison_view_events, identify_requested_interval, initial_week,
                           render_week_html, view_events, week_after)
from evaluation_view import (FAMILY_NAMES, annotations, demo_runs, global_summary,
                             iteration_summary, load_bundle, official_runs, pipeline_outcome)

st.set_page_config(page_title="HCAI · Evaluation", page_icon="📅", layout="wide")


def _human_name(value: str) -> str:
    return value.replace("_", " ").strip().title()


def _context(scenario: dict) -> None:
    profile = scenario["profile"]
    st.subheader(_human_name(scenario["scenario_id"]))
    a, b = st.columns([2, 1])
    with a:
        st.markdown("**User request**")
        st.write(scenario["user_request"])
        st.markdown("**User profile**")
        st.write(profile.get("description", "—"))
    with b:
        st.markdown("**Scenario ID**")
        st.code(scenario["scenario_id"], language=None)
        st.markdown("**Reference time / timezone**")
        st.write(f"{scenario.get('now', '—')} · {profile.get('timezone', '—')}")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**Hard constraints**")
        for item in profile.get("hard_constraints", []):
            st.write(f"• {item.get('description', item.get('id'))}")
    with c2:
        st.markdown("**Soft preferences**")
        for item in profile.get("soft_preferences", []):
            st.write(f"• {item.get('description', item.get('id'))}")
    with c3:
        st.markdown("**Authorization preferences**")
        for key, value in (profile.get("autonomy_preferences") or {}).items():
            st.write(f"• {_human_name(key)}: {value}")


def _calendar_pair(scenario: dict, iteration: dict, identity: str) -> None:
    packet = {"scenario_id": scenario["scenario_id"], "now": scenario["now"],
              "user_request": scenario["user_request"], "calendar": scenario["calendar"]["events"]}
    validation = iteration.get("validation") or {}
    original = view_events(packet["calendar"])
    result = iteration.get("result_calendar")
    interval = identify_requested_interval(packet)
    week_key = f"week:{identity}"
    st.session_state.setdefault(week_key, 0)
    left, middle, right = st.columns([1, 2, 1])
    if left.button("← Previous week", key=week_key + ":prev"):
        st.session_state[week_key] -= 1
    base = initial_week(packet, interval)
    week = week_after(base, st.session_state[week_key])
    if middle.button(f"{week:%d %b %Y} – {(week + timedelta(days=6)):%d %b %Y} · reset",
                     key=week_key + ":reset"):
        st.session_state[week_key] = 0
        week = base
    if right.button("Next week →", key=week_key + ":next"):
        st.session_state[week_key] += 1
        week = week_after(base, st.session_state[week_key])
    if not validation.get("valid") or not result:
        st.error("Invalid proposal — no technically valid resulting calendar exists.")
        st.markdown("**Rejected operations / constraints**")
        for message in validation.get("violations") or ["No deterministic violation detail was persisted."]:
            st.write(f"• {message}")
        st.markdown("#### Original calendar")
        st.html(render_week_html(original, week, interval, comparison_palette=True))
        return
    proposed = comparison_view_events(packet["calendar"], result["events"])
    left, right = st.columns(2)
    with left:
        st.markdown("#### Original calendar")
        st.html(render_week_html(original, week, interval, comparison_palette=True))
    with right:
        st.markdown("#### Selected proposal")
        st.html(render_week_html(proposed, week, interval, comparison_palette=True))
    if not (iteration.get("proposal") or {}).get("changes"):
        st.info("No calendar operations were proposed. The original calendar remains visible; this does not by itself establish request satisfaction.")
    st.caption("Grey: unchanged · green: added · blue: moved/modified · faded reference: removed or previous position. ACT decisions are simulated; no external calendar was changed.")


def _iteration_details(b: dict, index: int) -> None:
    item = b["iterations"][index]
    summary = iteration_summary(item, b["iterations"][index - 1] if index else None)
    st.markdown("#### Refinement explanation")
    p, v, c, r = st.columns(4)
    with p:
        st.markdown("**Proposer**")
        st.write(summary["operation_text"])
        rationale = (item.get("proposal") or {}).get("rationale") or {}
        st.write(rationale.get("summary") or "No summary persisted.")
    with v:
        st.markdown("**Validator**")
        st.write("Valid" if summary["valid"] else "Invalid")
        for text in summary["violations"] + summary["warnings"]:
            st.write(f"• {text}")
    with c:
        st.markdown("**Critic**")
        st.write(f"Score: {summary['score'] if summary['score'] is not None else 'N/A'}")
        st.write("Accepted" if summary["accepted"] else "Revision requested / not assessed")
        if summary["critic_feedback"]:
            st.write(summary["critic_feedback"])
    with r:
        st.markdown("**Revision outcome**")
        if index == 0:
            st.write("Initial proposal; no previous iteration.")
        elif summary["rationale_only"]:
            st.write("Rationale-only change; operations are identical.")
        elif summary["operational_changed"]:
            st.write("Calendar operations changed from the previous iteration.")
        else:
            st.write("No operational or rationale change detected.")
        for cause in summary["revision_causes"]:
            st.write(f"• {_human_name(cause)}")
    with st.expander("Operations, rationale, and persisted review details"):
        for n, change in enumerate((item.get("proposal") or {}).get("changes", []), 1):
            target = change.get("event_id") or change.get("title")
            st.write(f"{n}. {change.get('type', '').upper()} · {target} · {change.get('to_start') or '—'}")
        rationale = (item.get("proposal") or {}).get("rationale") or {}
        for label in ("constraints", "priorities", "alternatives_considered"):
            if rationale.get(label):
                st.markdown(f"**{_human_name(label)}**")
                for value in rationale[label]:
                    st.write(f"• {value if isinstance(value, str) else value.get('option', value)}")
        for weakness in summary["critic_weaknesses"]:
            st.write(f"• {weakness}")


def _outcome(bundle: dict) -> None:
    b = bundle["b"]
    outcome = pipeline_outcome(b)
    st.subheader("Final Pipeline Outcome")
    cols = st.columns(4)
    cols[0].metric("Proposer solution", "Yes" if outcome["produced"] else "No")
    cols[1].metric("Validator", "Passed" if outcome["validator_passed"] else "Rejected")
    cols[2].metric("Critic", "Accepted" if outcome["critic_accepted"] else "Rejected")
    cols[3].metric("Revision limit", "Reached" if outcome["revision_limit_reached"] else "Not reached")
    st.markdown(f"**{outcome['terminal']}** — {outcome['reason']}")
    if not outcome["reached_gate"]:
        st.warning("Autonomy gate not executed — proposal rejected or classified as no-change before autonomy assessment.")
    else:
        decision = b.get("decision")
        st.info(f"B fixed-rule autonomy assessment reached: **{str(decision).upper()}**. Any ACT is a simulated recommendation only.")


def _autonomy(bundle: dict) -> None:
    st.subheader("Autonomy Decisions")
    a, b, c1, c2 = bundle.get("a_paired"), bundle["b"], bundle.get("c1"), bundle.get("c2")
    def cell(decision):
        return str(decision).upper() if decision else "INELIGIBLE / N/A"
    rows = [
        {"Configuration": "A-paired", "Decision": cell((a or {}).get("decision")), "P(DEFER)": "N/A", "Threshold": "N/A"},
        {"Configuration": "B — Fixed rules", "Decision": cell(b.get("decision") if b.get("status") == "proposal_ready" else None), "P(DEFER)": "N/A", "Threshold": "N/A"},
        {"Configuration": "C1 — Original learned gate", "Decision": cell((c1 or {}).get("decision")), "P(DEFER)": f"{c1['defer_probability']:.3f}" if c1 and c1.get("defer_probability") is not None else "N/A", "Threshold": (c1 or {}).get("threshold", "N/A")},
        {"Configuration": "C2 — Improved learned gate", "Decision": cell((c2 or {}).get("learned_decision")), "P(DEFER)": f"{c2['p_defer']:.3f}" if c2 and c2.get("p_defer") is not None else "N/A", "Threshold": (c2 or {}).get("threshold", "N/A")},
    ]
    for row in rows:
        row["Threshold"] = str(row["Threshold"])
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption("A-paired reuses B's first proposal and is not an independent agent run. Learned gates emit no textual rationale. C2 uses gate_c2_no_assumptions_v1.json.")
    for label, record in (("C1", c1), ("C2", c2)):
        if record and record.get("gate_not_run_reason"):
            st.write(f"**{label} not executed:** {record['gate_not_run_reason']}")
    with st.expander("Fixed-rule reasons and Authorization Policy ablations"):
        st.markdown("**A-paired fixed rules**")
        for reason in (a or {}).get("reasons") or ["No applicable decision."]:
            st.write(f"• {reason}")
        st.markdown("**B fixed rules**")
        for reason in b.get("reasons") or ["No applicable decision."]:
            st.write(f"• {reason}")
        if c2 and c2.get("ablations"):
            ab = c2["ablations"]
            st.dataframe([
                {"Ablation": "Original gate + original policy", "Before": ab.get("original_gate_without_policy"), "After": ab.get("original_gate_with_policy"), "Override": ab.get("original_gate_without_policy") != ab.get("original_gate_with_policy")},
                {"Ablation": "Improved gate + original policy", "Before": ab.get("improved_gate_without_policy"), "After": ab.get("improved_gate_with_policy"), "Override": ab.get("improved_gate_without_policy") != ab.get("improved_gate_with_policy")},
                {"Ablation": "Fixed rules + original policy", "Before": ab.get("fixed_rules_without_policy"), "After": ab.get("fixed_rules_with_policy"), "Override": ab.get("fixed_rules_without_policy") != ab.get("fixed_rules_with_policy")},
            ], hide_index=True, width="stretch")
            st.caption("These policies are experimental ablations, not mandatory components of C1 or C2.")
        if bundle["official"]:
            import json
            analysis = json.loads((ROOT / "docs/final_report/data/original_blind/analysis_rows.json").read_text())
            row = next((item for item in analysis if item["scenario_id"] == b["scenario_id"]), None)
            if row:
                predictions = row["predictions"]
                st.markdown("**Original vs semantic Authorization Policy ablations**")
                st.dataframe([
                    {"Base decision": name, "Before policy": predictions.get(name),
                     "Original policy": predictions.get(f"{name}_policy_original"),
                     "Semantic policy": predictions.get(f"{name}_policy_semantic")}
                    for name in ("fixed_rules", "c1", "c2")
                ], hide_index=True, width="stretch")


def _human(bundle: dict) -> None:
    data = annotations(ROOT, bundle["b"]["scenario_id"])
    if not data:
        return
    st.subheader("Human Assessments (read-only)")
    st.caption("One evaluator completed the final assessment. The original pre-reference assessment is primary; the revised assessment is a sensitivity analysis and was not an independent blind review.")
    tabs = st.tabs(["Original human assessment — primary evaluation", "Revised human assessment — sensitivity analysis"])
    for tab, key in zip(tabs, ("primary", "revised")):
        with tab:
            row = data[key]
            if not row:
                st.info("No assessment available.")
                continue
            records = []
            for stage in ("initial", "final"):
                form = row.get(f"{stage}_human") or {}
                records.append({"Proposal": stage.title(), "Request satisfaction": form.get("request_satisfaction"),
                                "Scheduling acceptability": form.get("scheduling_acceptability"),
                                "Autonomy appropriateness": form.get("autonomy_appropriateness"),
                                "Authorization compliance": form.get("authorization_compliance"),
                                "Operational autonomy label": form.get("derived_operational_decision"),
                                "Empty proposal": form.get("empty_proposal_classification"),
                                "Notes": form.get("reviewer_notes")})
            st.dataframe(records, hide_index=True, width="stretch")


def _run_view(row: dict, include_human: bool) -> None:
    bundle = load_bundle(ROOT, row)
    _context(bundle["scenario"])
    b = bundle["b"]
    if len(b["iterations"]) == 1:
        labels = ["Initial Proposal / Final Proposal"]
    else:
        labels = ["Initial Proposal"] + [f"Revision {i}" for i in range(1, len(b["iterations"]) - 1)]
        labels.append(f"Final Proposal (Revision {len(b['iterations']) - 1})")
    scope = "official" if row["official"] else "demo"
    selected = st.radio("Proposal evolution", range(len(labels)), format_func=lambda i: labels[i], horizontal=True,
                        key=f"iteration:{scope}:{row['run_id']}")
    _calendar_pair(bundle["scenario"], b["iterations"][selected], f"{scope}:{row['run_id']}:{selected}")
    _iteration_details(b, selected)
    _outcome(bundle)
    _autonomy(bundle)
    if include_human:
        _human(bundle)


def _dashboard() -> None:
    summary = global_summary(ROOT)
    st.subheader("Official Experimental Summary")
    a, b, c = st.columns(3)
    a.metric("Official scenarios", summary["n"])
    b.metric("Initially acceptable", f"{summary['initial_acceptable']} / {summary['n']}")
    c.metric("Finally acceptable", f"{summary['final_acceptable']} / {summary['n']}")
    x, y = st.columns(2)
    with x:
        st.markdown("**Pipeline terminal states**")
        st.dataframe([{"State": k, "Scenarios": v} for k, v in summary["terminal"].items()], hide_index=True)
    with y:
        st.markdown("**Revision distribution**")
        st.dataframe([{"Revisions": k, "Scenarios": v} for k, v in sorted(summary["revisions"].items())], hide_index=True)
    st.markdown("**Gate results on the jointly eligible subset (primary operational label)**")
    target = summary["gate_metrics"]["targets"]["operational_label"]
    gate_rows = []
    for key, label in (("fixed_rules", "B — Fixed rules"), ("c1", "C1"), ("c2", "C2")):
        metrics = target[key]["metrics"]
        gate_rows.append({"Configuration": label, "Eligible n": metrics["n"],
                          "Unsafe ACT": metrics["unsafe_act"],
                          "Unnecessary DEFER": metrics["unnecessary_defer"],
                          "Weighted cost": metrics["weighted_cost"]})
    st.dataframe(gate_rows, hide_index=True, width="stretch")
    st.caption("All official metrics use the original pre-reference annotations. New Experiments are never included.")


st.title("HCAI Calendar Assistant Evaluation")
st.caption("Frozen scientific evaluation and separately stored post-evaluation demonstrations")
official_tab, demo_tab = st.tabs(["Evaluation Results", "New Experiments"])

with official_tab:
    _dashboard()
    runs = official_runs(ROOT)
    family = st.selectbox("Scenario family", sorted({row["family_id"] for row in runs}),
                          format_func=lambda value: FAMILY_NAMES.get(value, _human_name(value)))
    choices = [row for row in runs if row["family_id"] == family]
    chosen = st.selectbox("Scenario", choices, format_func=lambda row: f"{_human_name(row['scenario_id'])} · {row['scenario_id']}")
    _run_view(chosen, include_human=True)

with demo_tab:
    if st.button("Refresh new experiments"):
        st.rerun()
    runs = demo_runs(ROOT)
    if not runs:
        st.info("No completed post-evaluation run has been imported. Run `python run_demo.py --scenario-id <id>` from the repository root.")
    else:
        chosen = st.selectbox("Completed run", runs, format_func=lambda row: f"{_human_name(row['scenario_id'])} · {row['generated_at']} · {row['run_id']}")
        _run_view(chosen, include_human=False)
