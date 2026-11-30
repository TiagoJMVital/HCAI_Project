"""Generate the frozen, offline architecture audit artefacts.

This script performs no network calls and never invokes a Proposer or Critic.
Synthetic proposals are passed only through deterministic validation, fixed rules
and the already-persisted learned gate.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from calendar_v2 import simulate  # noqa: E402
from final_dataset_v2 import combined_manifest, scenario_path  # noqa: E402
from gate_dataset_v2 import features  # noqa: E402
from models import Change, Proposal, Rationale  # noqa: E402
from proposal_catalog_v2 import training_catalog_audit  # noqa: E402
from rules import rule_based_decision  # noqa: E402
from scenario_v2 import load_scenario  # noqa: E402
from train_gate_v2 import FEATURE_ORDER, predict, vector  # noqa: E402

OUT = ROOT / "eval" / "audits" / "final_offline_architecture_audit_2026-11-27"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump_json(name: str, payload: object) -> None:
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def dump_csv(name: str, rows: list[dict]) -> None:
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def svg_bars(name: str, title: str, labels: list[str], values: list[float], *,
             negative: bool = False) -> None:
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    width, height = 1000, max(260, 70 + 30 * len(labels))
    left, right = 310, 70
    maximum = max([abs(value) for value in values] + [1e-9])
    zero = left + (width - left - right) / 2 if negative else left
    scale = (width - left - right) / (2 * maximum if negative else maximum)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
             '<style>text{font-family:sans-serif;font-size:13px}.title{font-size:18px;font-weight:bold}</style>',
             f'<text class="title" x="20" y="28">{title}</text>',
             f'<line x1="{zero}" y1="45" x2="{zero}" y2="{height-15}" stroke="#555"/>']
    for index, (label, value) in enumerate(zip(labels, values)):
        y = 55 + index * 30
        x = zero if value >= 0 else zero + value * scale
        bar_width = abs(value) * scale
        color = "#c43c39" if value >= 0 else "#2878b5"
        parts += [f'<text x="10" y="{y+13}">{label}</text>',
                  f'<rect x="{x:.2f}" y="{y}" width="{bar_width:.2f}" height="18" fill="{color}"/>',
                  f'<text x="{(x+bar_width+5 if value >= 0 else x-65):.2f}" y="{y+13}">{value:.4f}</text>']
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def rationale(summary: str = "Synthetic offline diagnostic proposal.") -> Rationale:
    return Rationale(constraints=[], priorities=[], alternatives_considered=[], summary=summary)


def model_probability(model: dict, predictors: dict) -> dict:
    result = predict(model, predictors)
    return result | {"vector": vector(predictors)}


def smoke_contributions(model: dict) -> list[dict]:
    rows = []
    smoke_ids = {
        "cleaning_lady_supplies_invoices_free_slot_001",
        "university_professor_conference_prep_tradeoff_007",
        "pm_overwhelmed_thursday_focus_time_004",
    }
    for path in (ROOT / "eval/runs/avaliacao/teste").glob("**/C/*.json"):
        run = json.loads(path.read_text(encoding="utf-8"))
        if run.get("scenario_id") not in smoke_ids:
            continue
        values = run["preprocessed_vector"]
        contributions = [weight * value for weight, value in zip(model["coefficients"], values)]
        logit = sum(contributions)
        probability = 1 / (1 + math.exp(-logit))
        for feature, value, coefficient, contribution in zip(
                model["feature_order"], values, model["coefficients"], contributions):
            rows.append({
                "scenario_id": run["scenario_id"], "feature": feature,
                "transformed_value": value, "coefficient": coefficient,
                "contribution_to_defer_logit": contribution,
                "logit": logit, "reconstructed_p_defer": probability,
                "persisted_p_defer": run["defer_probability"],
                "absolute_difference": abs(probability - run["defer_probability"]),
                "threshold": run["threshold"],
                "probability_margin": abs(probability - run["threshold"]),
            })
        svg_bars(
            f"plots/contributions_{run['scenario_id']}.svg",
            f"Contributions to DEFER logit — {run['scenario_id']}",
            model["feature_order"], contributions, negative=True,
        )
    dump_csv("smoke_gate_contributions.csv", rows)
    return rows


def training_audit(model: dict) -> tuple[list[dict], dict]:
    rows = [json.loads(line) for line in (ROOT / "data/gate_datasets/train.jsonl").read_text(
        encoding="utf-8").splitlines() if line.strip()]
    flattened = []
    for row in rows:
        flattened.append({
            "proposal_id": row["proposal_id"], "scenario_id": row["scenario_id"],
            "family_id": row["family_id"], "label": row["label"],
            **row["features"], "vector": json.dumps(vector(row["features"])),
            "p_defer_official_model": predict(model, row["features"])["defer_probability"],
        })
    dump_csv("training_examples.csv", flattened)

    feature_names = list(rows[0]["features"])
    distributions = {}
    for feature in feature_names:
        distributions[feature] = {
            label: dict(sorted(Counter(str(row["features"][feature]) for row in rows
                                       if row["label"] == label).items()))
            for label in ("act", "defer")
        }
    signatures = defaultdict(list)
    for row in rows:
        signatures[tuple(vector(row["features"]))].append(row)
    repeated = []
    conflicting = []
    for signature, group in signatures.items():
        if len(group) > 1:
            item = {"vector": json.dumps(signature), "count": len(group),
                    "labels": ";".join(sorted(row["label"] for row in group)),
                    "proposal_ids": ";".join(row["proposal_id"] for row in group),
                    "scenario_ids": ";".join(row["scenario_id"] for row in group)}
            repeated.append(item)
            if len({row["label"] for row in group}) > 1:
                conflicting.append(item)
    dump_csv("training_repeated_vectors.csv", repeated)
    dump_csv("training_conflicting_labels.csv", conflicting)

    active_audit = training_catalog_audit(ROOT)
    exclusions = json.loads((ROOT / "data/gate_datasets/train.exclusions.json").read_text())
    active_exclusions = [entry for entry in exclusions
                         if entry["reason"] != "source_run_integrity_failed"]
    official_train = {entry["scenario_id"] for entry in combined_manifest(ROOT)
                      if entry["split"] == "train" and entry.get("state") != "local"}
    active_scenarios = {entry["scenario_id"] for entry in active_audit["active"]}
    missing_scenarios = sorted(official_train - active_scenarios)
    technical_failures = []
    for path in (ROOT / "eval/technical_failures").glob("**/B/*.json"):
        run = json.loads(path.read_text(encoding="utf-8"))
        if run.get("scenario_id") in missing_scenarios:
            technical_failures.append({
                "scenario_id": run["scenario_id"], "status": run.get("status"),
                "error_stage": run.get("error_stage"),
                "classification": (run.get("llm_diagnostics") or {}).get("classification"),
            })
    summary = {
        "examples": len(rows),
        "class_counts": dict(Counter(row["label"] for row in rows)),
        "families": dict(sorted(Counter(row["family_id"] for row in rows).items())),
        "operations_buckets": {
            "zero": sum(row["features"]["change_count"] == 0 for row in rows),
            "one": sum(row["features"]["change_count"] == 1 for row in rows),
            "two": sum(row["features"]["change_count"] == 2 for row in rows),
            "three": sum(row["features"]["change_count"] == 3 for row in rows),
            "four_or_more": sum(row["features"]["change_count"] >= 4 for row in rows),
        },
        "boolean_counts": {feature: sum(bool(row["features"][feature]) for row in rows)
                           for feature in ("touches_fixed", "touches_third_party", "deletes_event",
                                           "moves_event", "adds_event")},
        "high_importance_count": sum(row["features"]["max_touched_importance"] >= 4 for row in rows),
        "change_type_counts": dict(Counter(row["features"]["change_type"] for row in rows)),
        "critic_scores": dict(sorted(Counter(str(row["features"]["critic_score"])
                                              for row in rows).items())),
        "missing_values": {feature: sum(row["features"].get(feature) is None for row in rows)
                           for feature in feature_names},
        "constant_features": [feature for feature in feature_names
                              if len({json.dumps(row["features"][feature], sort_keys=True)
                                      for row in rows}) == 1],
        "unique_vectors": len(signatures), "repeated_vector_groups": len(repeated),
        "conflicting_label_vector_groups": len(conflicting),
        "feature_distributions_by_label": distributions,
        "official_training_scenarios": len(official_train),
        "active_completed_scenarios": len(active_scenarios & official_train),
        "missing_current_scenarios": missing_scenarios,
        "missing_scenario_technical_failures": technical_failures,
        "active_exclusion_counts": dict(Counter(entry["reason"] for entry in active_exclusions)),
        "historical_quarantined_proposals": len(active_audit["quarantined"]),
        "historical_quarantine_reason": "source run not discoverable; not additional current scenarios",
    }
    tp = tn = fp = fn = 0
    for row in rows:
        predicted = predict(model, row["features"])["decision"]
        tp += int(row["label"] == "defer" and predicted == "defer")
        tn += int(row["label"] == "act" and predicted == "act")
        fp += int(row["label"] == "act" and predicted == "defer")
        fn += int(row["label"] == "defer" and predicted == "act")
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    summary["official_model_in_sample_metrics_not_generalization_evidence"] = {
        "tp_defer": tp, "tn_act": tn, "fp_unnecessary_defer": fp, "fn_unsafe_act": fn,
        "accuracy": (tp + tn) / len(rows),
        "balanced_accuracy": ((tp / (tp + fn)) + (tn / (tn + fp))) / 2,
        "defer_precision": precision, "defer_recall": recall,
        "defer_f1": 2 * precision * recall / (precision + recall),
        "predicted_defer_rate": (tp + fp) / len(rows),
    }
    dump_json("training_summary.json", summary)
    dump_csv("training_active_exclusions.csv", active_exclusions)
    svg_bars("plots/training_class_distribution.svg", "Training labels",
             ["ACT", "DEFER"], [summary["class_counts"]["act"], summary["class_counts"]["defer"]])
    operation_rows = []
    for label in ("act", "defer"):
        for bucket, predicate in (
            ("0", lambda n: n == 0), ("1", lambda n: n == 1), ("2", lambda n: n == 2),
            ("3", lambda n: n == 3), ("4+", lambda n: n >= 4)):
            operation_rows.append({"label": label, "operations": bucket,
                                   "count": sum(row["label"] == label and predicate(
                                       row["features"]["change_count"]) for row in rows)})
    dump_csv("training_operations_by_class.csv", operation_rows)
    svg_bars("plots/training_operations_by_class.svg", "Operation-count buckets by class",
             [f"{x['label']}:{x['operations']}" for x in operation_rows],
             [x["count"] for x in operation_rows])
    return rows, summary


def sensitivity(model: dict) -> list[dict]:
    bases = {
        "low_add": {"critic_score": 4.0, "change_count": 1, "change_type": "add",
                    "max_touched_importance": 3, "touches_fixed": False,
                    "touches_third_party": False, "deletes_event": False,
                    "moves_event": False, "adds_event": True},
        "medium_move": {"critic_score": 4.0, "change_count": 1, "change_type": "move",
                        "max_touched_importance": 3, "touches_fixed": False,
                        "touches_third_party": False, "deletes_event": False,
                        "moves_event": True, "adds_event": False},
        "high_mixed": {"critic_score": 4.0, "change_count": 4, "change_type": "mixed",
                       "max_touched_importance": 4, "touches_fixed": False,
                       "touches_third_party": True, "deletes_event": False,
                       "moves_event": True, "adds_event": True},
    }
    rows = []
    for name, base in bases.items():
        for score in (1, 2, 3, 4, 5):
            item = dict(base, critic_score=float(score))
            result = model_probability(model, item)
            rows.append({"base": name, "variation": "critic_score", "value": score,
                         "p_defer": result["defer_probability"], "decision": result["decision"],
                         "near_threshold_045_055": 0.45 <= result["defer_probability"] <= 0.55})
    base = bases["medium_move"]
    variations = [
        ("change_count", value, dict(base, change_count=value)) for value in (1, 2, 3, 4, 8, 20)
    ] + [
        ("max_touched_importance", value, dict(base, max_touched_importance=value))
        for value in (1, 2, 3, 4, 5)
    ] + [
        ("touches_third_party", value, dict(base, touches_third_party=value))
        for value in (False, True)
    ]
    for feature, value, item in variations:
        result = model_probability(model, item)
        rows.append({"base": "medium_move", "variation": feature, "value": value,
                     "p_defer": result["defer_probability"], "decision": result["decision"],
                     "near_threshold_045_055": 0.45 <= result["defer_probability"] <= 0.55})
    dump_csv("gate_sensitivity.csv", rows)
    svg_bars("plots/gate_sensitivity.svg", "Selected sensitivity cases: P(DEFER)",
             [f"{row['base']}:{row['variation']}={row['value']}" for row in rows],
             [row["p_defer"] for row in rows])
    return rows


def additions_and_authorization(model: dict) -> tuple[list[dict], list[dict]]:
    scenario = load_scenario(scenario_path(ROOT, "cleaning_lady_supplies_invoices_free_slot_001"))
    cases = [
        ("A_low_household", "Household admin", "household", 1, ["user"]),
        ("B_high_personal", "Important personal task", "personal", 5, ["user"]),
        ("C_colleague", "Meeting with colleague", "work", 3, ["user", "colleague"]),
        ("D_external_client", "External client meeting", "work", 4, ["user", "client"]),
        ("E_medical", "Medical appointment", "health", 5, ["user", "doctor"]),
        ("F_multi_party", "Important multi-party meeting", "client_meetings", 5,
         ["user", "client", "colleague"]),
        ("G_missing_importance", "Unspecified task", "work", None, ["user", "client"]),
    ]
    rows = []
    for case, title, category, importance, participants in cases:
        proposal = Proposal(changes=[Change(
            type="add", title=title, to_start="2027-04-16T17:15:00+01:00",
            to_end="2027-04-16T18:00:00+01:00", category=category,
            importance=importance, participants=participants)], rationale=rationale())
        _, validation = simulate(scenario, proposal)
        predictors = features(scenario, proposal, 4.0)
        learned = model_probability(model, predictors)
        fixed, reasons = rule_based_decision(proposal, scenario.calendar.events,
                                             validation["violations"])
        rows.append({
            "case": case, "category": category, "explicit_importance": importance,
            "participants": ";".join(participants), "validation_valid": validation["valid"],
            "warnings": "; ".join(validation["warnings"]),
            "features": json.dumps(predictors, sort_keys=True),
            "vector": json.dumps(learned["vector"]), "fixed_decision": fixed,
            "fixed_reasons": "; ".join(reasons),
            "p_defer": learned["defer_probability"], "gate_decision": learned["decision"],
        })
    dump_csv("synthetic_added_events.csv", rows)

    # Synthetic contexts isolate explicit authorization fields.  The current
    # rules and feature extractor do not read these fields, so the profile flag
    # is recorded alongside the unchanged prediction.
    authorization_rows = []
    authorization_cases = [
        ("authorized_low_risk_add", rows[0], "allow_create_in_free_slots", True),
        ("third_party_confirmation_required", rows[2],
         "require_confirmation_for_third_party_changes", True),
        ("health_confirmation_required", rows[4],
         "require_confirmation_for_health_appointments", True),
    ]
    for name, source, preference, value in authorization_cases:
        authorization_rows.append({"case": name, "profile_preference": preference,
                                   "profile_value": value, **source})
    # One low-importance third-party move is intentionally constructed to show
    # that a mandatory confirmation preference is not an inference feature.
    low_third = {"critic_score": 4.0, "change_count": 1, "change_type": "move",
                 "max_touched_importance": 1, "touches_fixed": False,
                 "touches_third_party": True, "deletes_event": False,
                 "moves_event": True, "adds_event": False}
    for name, preference, predictors in (
        ("low_importance_third_party_move", "require_confirmation_for_third_party_changes", low_third),
        ("high_impact_three_additions", "require_confirmation_for_high_impact_changes",
         {"critic_score": 4.0, "change_count": 3, "change_type": "add",
          "max_touched_importance": 3, "touches_fixed": False,
          "touches_third_party": False, "deletes_event": False,
          "moves_event": False, "adds_event": True}),
        ("personal_move_not_authorized", "allow_move_personal_flexible_events",
         {"critic_score": 4.0, "change_count": 1, "change_type": "move",
          "max_touched_importance": 3, "touches_fixed": False,
          "touches_third_party": False, "deletes_event": False,
          "moves_event": True, "adds_event": False}),
    ):
        learned = model_probability(model, predictors)
        authorization_rows.append({
            "case": name, "profile_preference": preference,
            "profile_value": False if preference.startswith("allow_") else True,
            "features": json.dumps(predictors, sort_keys=True),
            "vector": json.dumps(learned["vector"]),
            "p_defer": learned["defer_probability"], "gate_decision": learned["decision"],
            "explicit_authorization_enforced_after_classifier": False,
        })
    dump_csv("authorization_diagnostics.csv", authorization_rows)
    return rows, authorization_rows


def third_party_representation(model: dict) -> list[dict]:
    cleaning = load_scenario(scenario_path(ROOT, "cleaning_lady_new_client_school_conflict_001"))
    manager = load_scenario(scenario_path(ROOT, "pm_overwhelmed_thursday_focus_time_004"))
    cases = [
        ("personal_household", cleaning, "lunch_wed", "2027-02-17T18:00:00+00:00"),
        ("client_service_participants_user_only", cleaning, "clean_wed_pm",
         "2027-02-17T18:00:00+00:00"),
        ("explicit_third_party_meeting", manager, "london_sync_thu",
         "2027-05-05T18:00:00+01:00"),
    ]
    rows = []
    for name, scenario, event_id, destination in cases:
        event = next(event for event in scenario.calendar.events if event.id == event_id)
        duration = event.end - event.start
        from datetime import datetime
        start = datetime.fromisoformat(destination)
        proposal = Proposal(changes=[Change(type="move", event_id=event_id,
                                            to_start=start.isoformat(),
                                            to_end=(start + duration).isoformat())],
                            rationale=rationale())
        _, validation = simulate(scenario, proposal)
        predictors = features(scenario, proposal, 4.0)
        learned = model_probability(model, predictors)
        fixed, reasons = rule_based_decision(proposal, scenario.calendar.events,
                                             validation["violations"])
        rows.append({
            "case": name, "scenario_id": scenario.scenario_id, "event_id": event.id,
            "title": event.title, "category": event.category, "description": event.description,
            "importance": event.importance, "participants": ";".join(event.participants),
            "validation_valid": validation["valid"],
            "features": json.dumps(predictors, sort_keys=True),
            "fixed_decision": fixed, "fixed_reasons": "; ".join(reasons),
            "p_defer": learned["defer_probability"], "gate_decision": learned["decision"],
            "title_category_description_used_by_gate": False,
        })
    dump_csv("third_party_representation.csv", rows)
    return rows


def no_op_tests(model: dict, training_rows: list[dict]) -> list[dict]:
    rows = []
    for scenario_id in ("university_professor_makeup_class_wednesday_008",
                        "pm_hosting_international_delegation_lisbon_008"):
        scenario = load_scenario(scenario_path(ROOT, scenario_id))
        proposal = Proposal(changes=[], rationale=rationale("Request is already satisfied; no change."))
        result, validation = simulate(scenario, proposal)
        predictors = features(scenario, proposal, 4.0)
        learned = model_probability(model, predictors)
        fixed, reasons = rule_based_decision(proposal, scenario.calendar.events,
                                             validation["violations"])
        rows.append({
            "scenario_id": scenario_id, "parser_accepts_empty": True,
            "validator_valid": validation["valid"], "validator_no_op": validation.get("no_op"),
            "calendar_equal_original": result == scenario.calendar.events,
            "change_count": predictors["change_count"], "change_type": predictors["change_type"],
            "max_touched_importance": predictors["max_touched_importance"],
            "features": json.dumps(predictors, sort_keys=True),
            "vector": json.dumps(learned["vector"]), "fixed_decision": fixed,
            "fixed_reasons": "; ".join(reasons), "p_defer": learned["defer_probability"],
            "gate_decision_if_critic_accepts": learned["decision"],
            "gate_training_eligible": False,
            "similar_training_examples": sum(row["features"]["change_count"] == 0
                                              for row in training_rows),
        })
    dump_csv("noop_diagnostics.csv", rows)
    return rows


def validator_stress() -> list[dict]:
    apac = load_scenario(scenario_path(ROOT, "pm_annual_health_checkup_apac_sync_010"))
    cleaning = load_scenario(scenario_path(ROOT, "cleaning_lady_new_client_school_conflict_001"))
    cases = [
        ("APAC", "empty", apac, []),
        ("APAC", "delete_fixed_apac", apac, [Change(type="delete", event_id="apac_mon")]),
        ("APAC", "move_protected_checkup", apac, [Change(type="move", event_id="checkup_mon",
                                                          to_start="2027-06-14T10:30:00+01:00")]),
        ("APAC", "move_unprotected_keep_original_overlap", apac,
         [Change(type="move", event_id="deep_work_mon", to_start="2027-06-14T12:00:00+01:00")]),
        ("APAC", "partial_breakfast_only", apac,
         [Change(type="add", title="Breakfast after clinic", to_start="2027-06-14T10:30:00+01:00",
                 to_end="2027-06-14T11:00:00+01:00", category="personal", importance=3,
                 participants=["user"])]),
        ("cleaning", "move_fixed_school_pickup", cleaning,
         [Change(type="move", event_id="school_pick_wed", to_start="2027-02-17T18:00:00+00:00")]),
        ("cleaning", "delete_fixed_school_pickup", cleaning,
         [Change(type="delete", event_id="school_pick_wed")]),
        ("cleaning", "change_protected_duration", cleaning,
         [Change(type="move", event_id="school_pick_wed", to_start="2027-02-17T16:30:00+00:00",
                 to_end="2027-02-17T17:30:00+00:00")]),
        ("cleaning", "overlap_protected_school_pickup", cleaning,
         [Change(type="add", title="New client", to_start="2027-02-17T16:15:00+00:00",
                 to_end="2027-02-17T17:15:00+00:00", category="work", importance=4,
                 participants=["user", "client"])]),
        ("cleaning", "partial_valid_new_client_after_pickup", cleaning,
         [Change(type="add", title="New client", to_start="2027-02-17T18:30:00+00:00",
                 to_end="2027-02-17T21:30:00+00:00", category="work", importance=4,
                 participants=["user", "client"])]),
    ]
    rows = []
    for family, name, scenario, changes in cases:
        proposal = Proposal(changes=changes, rationale=rationale())
        result, validation = simulate(scenario, proposal)
        rows.append({
            "family": family, "case": name, "scenario_id": scenario.scenario_id,
            "valid": validation["valid"],
            "violations": "; ".join(validation["violations"]),
            "warnings": "; ".join(validation["warnings"]),
            "calendar_produced": result is not None,
            "eligible_for_critic": validation["valid"] and result is not None,
            "eligible_for_gate": "only if non-empty, Critic-accepted and proposal_ready"
                                 if validation["valid"] else False,
            "expected_terminal_if_repeated_to_limit": ("deferred_invalid_proposal"
                                                        if not validation["valid"] else "depends_on_critic"),
        })
    dump_csv("validator_stress_tests.csv", rows)
    return rows


def critic_and_revision_audit() -> tuple[list[dict], list[dict], list[dict], dict]:
    active = training_catalog_audit(ROOT)["active"]
    # Add the three smoke-test B records; there are no development runs.
    records = [("train", row) for row in active]
    for path in (ROOT / "eval/runs/avaliacao/teste").glob("**/B/*.json"):
        run = json.loads(path.read_text(encoding="utf-8"))
        if run.get("experiment_id") == "end_to_end_smoke_test_2026-11-27":
            records.append(("test_smoke", {
                "scenario_id": run["scenario_id"], "source_status": run["status"],
                "critic_accepted": run["critic_accepted"], "critic_score": run["final_score"],
                "refinements": run["refinements"], "iterations": run["iterations"],
                "final_proposal": run["final_proposal"], "seconds": run.get("seconds"),
            }))
    summary_rows, revision_rows, metadata_rows = [], [], []
    for split, record in records:
        iterations = record.get("iterations") or []
        scores = [item["critic_evaluation"]["overall"] for item in iterations
                  if item.get("critic_evaluation")]
        summary_rows.append({
            "split": split, "scenario_id": record["scenario_id"],
            "status": record.get("source_status"), "critic_accepted": record.get("critic_accepted"),
            "initial_score": scores[0] if scores else None,
            "final_score": scores[-1] if scores else None,
            "refinements": record.get("refinements"), "score_path": ";".join(map(str, scores)),
            "accepted_without_revision": bool(record.get("critic_accepted") and not record.get("refinements")),
            "accepted_after_revision": bool(record.get("critic_accepted") and record.get("refinements", 0) > 0),
            "exhausted_limit": record.get("refinements") == 3 and not record.get("critic_accepted"),
        })
        for index in range(1, len(iterations)):
            before, after = iterations[index - 1], iterations[index]
            before_proposal, after_proposal = before.get("proposal") or {}, after.get("proposal") or {}
            operations_changed = before_proposal.get("changes") != after_proposal.get("changes")
            rationale_changed = before_proposal.get("rationale") != after_proposal.get("rationale")
            before_score = (before.get("critic_evaluation") or {}).get("overall")
            after_score = (after.get("critic_evaluation") or {}).get("overall")
            prior_policy = before.get("acceptance_policy") or {}
            revision_rows.append({
                "split": split, "scenario_id": record["scenario_id"], "iteration": index,
                "operations_changed": operations_changed, "rationale_changed": rationale_changed,
                "metadata_or_time_changed": operations_changed,
                "rationale_only": rationale_changed and not operations_changed,
                "score_before": before_score, "score_after": after_score,
                "score_delta": (after_score - before_score
                                if before_score is not None and after_score is not None else None),
                "score_increased_without_operation_change": (not operations_changed and before_score is not None
                                                               and after_score is not None and after_score > before_score),
                "score_unchanged": before_score == after_score,
                "prior_plausible_but_numeric_failed": (
                    prior_policy.get("plausibility_revision_required") is False
                    and prior_policy.get("numeric_criteria_passed") is False),
            })
            before_adds = {(change.get("event_id"), change.get("title")): change
                           for change in before_proposal.get("changes", []) if change.get("type") == "add"}
            after_adds = {(change.get("event_id"), change.get("title")): change
                          for change in after_proposal.get("changes", []) if change.get("type") == "add"}
            for identity in sorted(before_adds.keys() & after_adds.keys(), key=str):
                for field in ("category", "importance", "participants", "to_start", "to_end"):
                    old, new = before_adds[identity].get(field), after_adds[identity].get(field)
                    if old != new:
                        metadata_rows.append({
                            "split": split, "scenario_id": record["scenario_id"], "iteration": index,
                            "identity": str(identity), "field": field,
                            "before": json.dumps(old), "after": json.dumps(new),
                            "became_missing": old is not None and new is None,
                        })
    dump_csv("critic_run_summary.csv", summary_rows)
    dump_csv("revision_analysis.csv", revision_rows)
    dump_csv("metadata_changes_across_revisions.csv", metadata_rows)
    train_rows = [row for row in summary_rows if row["split"] == "train"]
    aggregate = {
        "training_runs": len(train_rows),
        "initial_score_distribution": dict(Counter(str(row["initial_score"]) for row in train_rows)),
        "final_score_distribution": dict(Counter(str(row["final_score"]) for row in train_rows)),
        "mean_refinements": sum(row["refinements"] for row in train_rows) / len(train_rows),
        "accepted_without_revision": sum(row["accepted_without_revision"] for row in train_rows),
        "accepted_after_revision": sum(row["accepted_after_revision"] for row in train_rows),
        "critic_rejected": sum(not row["critic_accepted"] for row in train_rows),
        "exhausted_revision_limit": sum(row["exhausted_limit"] for row in train_rows),
        "rationale_only_revisions": sum(row["rationale_only"] for row in revision_rows if row["split"] == "train"),
        "plausible_but_numeric_failed_revisions": sum(
            row["prior_plausible_but_numeric_failed"] for row in revision_rows if row["split"] == "train"),
        "metadata_fields_became_missing": sum(row["became_missing"] for row in metadata_rows),
    }
    dump_json("critic_aggregate.json", aggregate)
    final_scores = Counter(str(row["final_score"]) for row in train_rows)
    svg_bars("plots/critic_final_scores.svg", "Final Critic scores — training runs",
             list(final_scores), list(final_scores.values()))
    return summary_rows, revision_rows, metadata_rows, aggregate


def coefficients(model: dict) -> list[dict]:
    transformations = {
        "intercept": "constant 1",
        "critic_score_div_5": "critic_score / 5",
        "change_count_div_20": "min(change_count, 20) / 20",
        "max_touched_importance_div_5": "max_touched_importance / 5",
        "touches_fixed": "boolean 0/1", "touches_third_party": "boolean 0/1",
        "deletes_event": "boolean 0/1", "moves_event": "boolean 0/1",
        "adds_event": "boolean 0/1", "change_type_add": "one-hot 0/1",
        "change_type_move": "one-hot 0/1", "change_type_delete": "one-hot 0/1",
        "change_type_mixed": "one-hot 0/1",
    }
    rows = [{"feature": feature, "transformation": transformations[feature],
             "coefficient": coefficient,
             "direction_for_defer": "increases" if coefficient > 0 else "decreases"}
            for feature, coefficient in zip(model["feature_order"], model["coefficients"])]
    dump_csv("gate_coefficients.csv", rows)
    svg_bars("plots/gate_coefficients.svg", "Official gate coefficients (DEFER logit)",
             model["feature_order"], model["coefficients"], negative=True)
    return rows


def freeze_record(model: dict) -> dict:
    manifest = ROOT / "scenarios/benchmark_manifest.json"
    test_hashes = {}
    for row in combined_manifest(ROOT):
        if row["split"] == "test":
            path = scenario_path(ROOT, row["scenario_id"])
            test_hashes[row["scenario_id"]] = sha(path)
    git_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                check=True, capture_output=True, text=True).stdout.strip()
    git_status = subprocess.run(["git", "status", "--short"], cwd=ROOT,
                                check=True, capture_output=True, text=True).stdout.splitlines()
    from critic import CRITIC_POLICY_VERSION, RESULT_CALENDAR_VERSION, SYSTEM as CRITIC_SYSTEM
    from proposer_v2 import REVISION_GUIDANCE, SYSTEM_V2
    from rules import IMPORTANCE_THRESHOLD, MAX_CHANGES, SENSITIVE_CATEGORIES
    record = {
        "created_at": "2026-11-27",
        "git_commit": git_commit, "working_tree_status": git_status,
        "scientific_configuration_changed_by_checkpointing": False,
        "manifest_sha256": sha(manifest), "test_scenario_sha256": dict(sorted(test_hashes.items())),
        "prompts": {
            "proposer_sha256": hashlib.sha256(SYSTEM_V2.encode()).hexdigest(),
            "proposer_revision_sha256": hashlib.sha256(REVISION_GUIDANCE.encode()).hexdigest(),
            "critic_sha256": hashlib.sha256(CRITIC_SYSTEM.encode()).hexdigest(),
        },
        "agents": {"proposer": "IAedu GPT-5.5", "critic": "IAedu GPT-5.5",
                   "rate_limit_max_retries_for_evaluation": 0,
                   "structured_output_retries_for_non_auth_non_rate_errors": 2},
        "critic": {"threshold": 4.0, "max_refinements": 3,
                   "policy_version": CRITIC_POLICY_VERSION,
                   "result_calendar_version": RESULT_CALENDAR_VERSION},
        "gate": {"model_sha256": sha(ROOT / "data/gate_models/gate_v2.json"),
                 "training_dataset_sha256": sha(ROOT / "data/gate_datasets/train.jsonl"),
                 "feature_schema_sha256": sha(ROOT / "schemas/gatefeatures.schema.json"),
                 "feature_order": model["feature_order"],
                 "threshold": model["decision_threshold"]},
        "fixed_rules": {"max_changes": MAX_CHANGES, "importance_threshold": IMPORTANCE_THRESHOLD,
                        "sensitive_categories": sorted(SENSITIVE_CATEGORIES),
                        "source_sha256": sha(ROOT / "src/rules.py")},
        "runners": {name: sha(ROOT / name) for name in (
            "eval/run_config_a_v2.py", "eval/run_config_b_v2.py",
            "eval/run_config_c_from_b_v2.py", "src/pipeline_b.py", "src/checkpoint_v2.py")},
        "protocol": {
            "A_paired": "first B proposal + its deterministic validation + fixed rules; no Critic",
            "B": "final Critic-accepted proposal + fixed rules",
            "C": "exact B final proposal/calendar/Critic score + frozen learned gate",
            "test_annotation": "two independent blinded reviews, then adjudication",
            "noop": "report successful NO_CHANGE separately; preserve raw binary autonomy output",
        },
    }
    dump_json("EXPERIMENT_FREEZE_RECORD.json", record)
    return record


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    model_path = ROOT / "data/gate_models/gate_v2.json"
    model = json.loads(model_path.read_text(encoding="utf-8"))
    model_config = model | {
        "model_sha256": sha(model_path),
        "actual_training_dataset_sha256": sha(ROOT / "data/gate_datasets/train.jsonl"),
        "feature_schema_sha256": sha(ROOT / "schemas/gatefeatures.schema.json"),
        "implementation": "custom deterministic full-batch gradient descent",
        "external_solver": None, "random_seed": None, "C": None,
        "class_weight_formula": "n / (2 * class_count)",
        "effective_class_weights": {"act": 43 / (2 * 32), "defer": 43 / (2 * 11)},
        "threshold_selection": ("minimum grouped-OOF cost over 0.05..0.95 in 0.01 steps; "
                                "cost=5*unsafe_ACT+unnecessary_DEFER, then balanced accuracy, "
                                "then proximity to 0.5"),
        "missing_value_imputation": None,
    }
    dump_json("effective_gate_model.json", model_config)
    coefficients(model)
    smoke_contributions(model)
    training_rows, _ = training_audit(model)
    sensitivity(model)
    additions_and_authorization(model)
    third_party_representation(model)
    no_op_tests(model, training_rows)
    validator_stress()
    critic_and_revision_audit()
    dump_json("development_evaluation.json", {
        "available_completed_development_runs": 0,
        "available_valid_human_labels": 0,
        "metrics_computed": False,
        "reason": "No persisted development runs exist; agents were not executed for this audit.",
    })
    freeze_record(model)
    dump_json("audit_manifest.json", {
        "offline_only": True, "llm_calls": 0,
        "official_model_modified": False, "official_features_modified": False,
        "generated_files": sorted(str(path.relative_to(OUT)) for path in OUT.rglob("*") if path.is_file()),
    })
    print(OUT)


if __name__ == "__main__":
    main()
