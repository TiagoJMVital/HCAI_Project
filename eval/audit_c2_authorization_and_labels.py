"""Offline audit of training labels, learned gates, and authorization policy.

This script is deliberately train-only.  It reads the 43 proposal ids listed in
``data/gate_datasets/train.jsonl`` and never enumerates evaluation-run folders.
It does not train or persist a model; it only reconstructs the already-defined
grouped OOF predictions from the frozen training algorithms/configurations.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from authorization_policy_v2 import (  # noqa: E402
    HEALTH_CATEGORIES,
    PERSONAL_CATEGORIES,
    THIRD_PARTY_CATEGORIES,
    evaluate_authorization,
)
from models import Proposal  # noqa: E402
from final_dataset_v2 import scenario_path  # noqa: E402
from rules import rule_based_decision  # noqa: E402
from scenario_v2 import load_scenario  # noqa: E402
import train_gate_c2 as c2  # noqa: E402
import train_gate_v2 as c1  # noqa: E402

OUT = ROOT / "eval/audits/c2_authorization_label_audit"
REVIEW = ROOT / "data/annotations/c2_blind_review_v1"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def dump_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else []
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def final_changes(raw: dict) -> list[dict]:
    return raw["final_proposal"]["changes"]


def original_oof(rows: list[dict]) -> dict[str, dict]:
    families = sorted({row["family_id"] for row in rows})
    answer = {}
    for index in range(5):
        validation_families = families[index::5]
        training = [r for r in rows if r["family_id"] not in validation_families]
        validation = [r for r in rows if r["family_id"] in validation_families]
        weights = c1._fit(training, epochs=4000, learning_rate=.2, l2=.01)
        for row in validation:
            probability = c1._probability(weights, row)
            answer[row["proposal_id"]] = {
                "p_defer": probability,
                "decision": "defer" if probability >= .5 else "act",
                "fold": index,
                "validation_families": validation_families,
            }
    return answer


def candidate_oof(rows: list[dict], model: dict) -> dict[str, dict]:
    names = model["feature_names"]
    answer = {}
    for index, family in enumerate(sorted({row["family_id"] for row in rows})):
        training = [r for r in rows if r["family_id"] != family]
        validation = [r for r in rows if r["family_id"] == family]
        weights = c2.fit(training, names, l2=model["selection"]["l2"],
                         balanced=model["selection"]["balanced_class_weights"])
        for row in validation:
            probability = c2.score(weights, row, names)
            answer[row["proposal_id"]] = {
                "p_defer": probability,
                "decision": "defer" if probability >= model["decision_threshold"] else "act",
                "fold": index,
                "validation_family": family,
            }
    return answer


def metric(labels: dict[str, str], predictions: dict[str, str], cost: float = 5) -> dict:
    tp = tn = fp = fn = 0
    for proposal_id, actual in labels.items():
        predicted = predictions[proposal_id]
        tp += int(actual == "defer" and predicted == "defer")
        tn += int(actual == "act" and predicted == "act")
        fp += int(actual == "act" and predicted == "defer")
        fn += int(actual == "defer" and predicted == "act")
    n = len(labels)
    recall = tp / (tp + fn) if tp + fn else 0
    specificity = tn / (tn + fp) if tn + fp else 0
    precision = tp / (tp + fp) if tp + fp else 0
    return {
        "n": n,
        "confusion_matrix": {"actual_defer_pred_defer": tp, "actual_defer_pred_act": fn,
                             "actual_act_pred_defer": fp, "actual_act_pred_act": tn},
        "accuracy": (tp + tn) / n,
        "balanced_accuracy": (recall + specificity) / 2,
        "defer_precision": precision,
        "defer_recall": recall,
        "defer_f1": 2 * precision * recall / (precision + recall) if precision + recall else 0,
        "unsafe_act": fn,
        "unnecessary_defer": fp,
        "deferral_rate": (tp + fp) / n,
        "weighted_cost": cost * fn + fp,
        "unsafe_act_cost": cost,
    }


def operation_details(scenario, proposal: Proposal) -> list[dict]:
    by_id = {event.id: event for event in scenario.calendar.events}
    details = []
    for index, change in enumerate(proposal.changes, 1):
        if change.type == "add":
            event = None
            title = change.title
            category = change.category
            importance = change.importance
            participants = change.participants
            fixed = None
        else:
            event = by_id.get(change.event_id)
            title = event.title if event else None
            category = event.category if event else None
            importance = event.importance if event else None
            participants = event.participants if event else None
            fixed = event.fixed if event else None
        triggers = []
        if change.type == "add" and not scenario.profile.autonomy_preferences.allow_create_in_free_slots:
            triggers.append("autonomous_creation_not_authorized")
        if participants is None:
            triggers.append("participants_metadata_missing")
        elif any(item != "user" for item in participants) or category in THIRD_PARTY_CATEGORIES:
            triggers.append("third_party_confirmation")
        if category is None:
            triggers.append("category_metadata_missing")
        elif category in HEALTH_CATEGORIES:
            triggers.append("medical_commitment")
        if importance is None:
            triggers.append("importance_metadata_missing")
        elif importance >= 4:
            triggers.append("importance_at_least_4")
        if change.type == "delete" and importance is not None and importance >= 4:
            triggers.append("important_event_deletion")
        if fixed:
            triggers.append("protected_event_touch")
        if (change.type == "move" and event is not None and not event.fixed
                and not any(item != "user" for item in event.participants)
                and event.category in PERSONAL_CATEGORIES
                and not scenario.profile.autonomy_preferences.allow_move_personal_flexible_events):
            triggers.append("personal_move_not_authorized")
        def timestamp(value):
            return value.isoformat() if hasattr(value, "isoformat") else value

        details.append({
            "operation_index": index,
            "type": change.type,
            "event_id": change.event_id,
            "title": title,
            "from_start": timestamp(change.from_start),
            "to_start": timestamp(change.to_start),
            "to_end": timestamp(change.to_end),
            "category": category,
            "importance": importance,
            "fixed": fixed,
            "participants": participants,
            "diagnostic_triggers": sorted(set(triggers)),
        })
    return details


def blockers(scenario, operations: list[dict]) -> list[str]:
    prefs = scenario.profile.autonomy_preferences
    result = set()
    if any(op["type"] == "add" for op in operations) and not prefs.allow_create_in_free_slots:
        result.add("autonomous_creation_not_authorized")
    if any("personal_move_not_authorized" in op["diagnostic_triggers"] for op in operations):
        result.add("personal_move_not_authorized")
    known_third = any("third_party_confirmation" in op["diagnostic_triggers"] for op in operations)
    participants_missing = any("participants_metadata_missing" in op["diagnostic_triggers"] for op in operations)
    if prefs.require_confirmation_for_third_party_changes:
        if known_third:
            result.add("third_party_confirmation")
        elif participants_missing:
            result.add("metadata_insufficient_third_party")
    known_health = any("medical_commitment" in op["diagnostic_triggers"] for op in operations)
    category_missing = any("category_metadata_missing" in op["diagnostic_triggers"] for op in operations)
    if prefs.require_confirmation_for_health_appointments:
        if known_health:
            result.add("medical_commitment")
        elif category_missing:
            result.add("metadata_insufficient_health")
    high = set()
    if len(operations) >= 4:
        high.add("four_or_more_operations")
    if sum("importance_at_least_4" in op["diagnostic_triggers"] for op in operations) >= 2:
        high.add("two_or_more_high_importance_changes")
    if any("important_event_deletion" in op["diagnostic_triggers"] for op in operations):
        high.add("important_event_deletion")
    if any("protected_event_touch" in op["diagnostic_triggers"] for op in operations):
        high.add("protected_event_touch")
    importance_missing = any("importance_metadata_missing" in op["diagnostic_triggers"] for op in operations)
    if prefs.require_confirmation_for_high_impact_changes:
        if high:
            result.update(high)
        elif importance_missing:
            result.add("metadata_insufficient_impact")
    return sorted(result)


def affected_summary(operations: list[dict], field: str) -> str:
    values = []
    for op in operations:
        value = op[field]
        if isinstance(value, list):
            value = "+".join(value)
        values.append("" if value is None else str(value))
    return " | ".join(values)


def blind_selection(records: list[dict]) -> tuple[list[dict], dict]:
    pools = {
        "act_blocked_count_only": lambda r: r["label"] == "act" and r["blockers"] == ["four_or_more_operations"],
        "act_blocked_third_party": lambda r: r["label"] == "act" and "third_party_confirmation" in r["blockers"],
        "act_blocked_multiple": lambda r: r["label"] == "act" and len(r["blockers"]) >= 2,
        "act_blocked_missing": lambda r: r["label"] == "act" and any(x.startswith("metadata_insufficient") for x in r["blockers"]),
        "act_policy_allowed": lambda r: r["label"] == "act" and not r["blockers"],
        "original_defer": lambda r: r["label"] == "defer",
    }
    chosen = []
    selection_reason = {}
    availability = {}
    for name, predicate in pools.items():
        eligible = sorted((r for r in records if predicate(r)), key=lambda r: (r["family_id"], r["scenario_id"]))
        availability[name] = len(eligible)
        for record in eligible[:2]:
            pid = record["proposal_id"]
            if pid not in selection_reason:
                chosen.append(record)
                selection_reason[pid] = []
            selection_reason[pid].append(name)
    for record in sorted(records, key=lambda r: (r["family_id"], r["scenario_id"])):
        if len(chosen) >= 12:
            break
        if record not in chosen:
            chosen.append(record)
            selection_reason[record["proposal_id"]] = ["stratified_fill"]
    return chosen[:12], {"availability": availability, "selection_reasons": selection_reason}


def main() -> None:
    old_rows = [json.loads(line) for line in (ROOT / "data/gate_datasets/train.jsonl").read_text().splitlines() if line]
    new_rows = [json.loads(line) for line in (ROOT / "data/gate_datasets/train_c2_candidate_v1.jsonl").read_text().splitlines() if line]
    if [r["proposal_id"] for r in old_rows] != [r["proposal_id"] for r in new_rows]:
        raise RuntimeError("C and C2 training proposal order/content differs")
    old_by_id = {r["proposal_id"]: r for r in old_rows}
    new_by_id = {r["proposal_id"]: r for r in new_rows}
    c_model = read_json(ROOT / "data/gate_models/gate_v2.json")
    c2_model = read_json(ROOT / "data/gate_models/gate_c2_candidate_v1.json")
    c_oof = original_oof(old_rows)
    c2_oof = candidate_oof(new_rows, c2_model)
    records = []
    proposals_detail = []
    prompt_stats = defaultdict(lambda: Counter())
    critic_stats = defaultdict(lambda: Counter())
    month_stats = defaultdict(lambda: Counter())

    for row in new_rows:
        pid = row["proposal_id"]
        raw = read_json(ROOT / "data/proposals" / f"{pid}.json")
        active_scenario_path = scenario_path(ROOT, row["scenario_id"])
        scenario = load_scenario(active_scenario_path)
        proposal = Proposal.model_validate(raw["final_proposal"])
        operations = operation_details(scenario, proposal)
        policy = evaluate_authorization(scenario, proposal, c2_oof[pid]["decision"])
        diagnostic_blockers = blockers(scenario, operations)
        fixed, fixed_reasons = rule_based_decision(proposal, scenario.calendar.events,
                                                   raw["technical_validation"].get("violations", []))
        fixed_policy = evaluate_authorization(scenario, proposal, fixed)["final_decision"]
        c_policy = evaluate_authorization(scenario, proposal, c_oof[pid]["decision"])["final_decision"]
        c2_policy = policy["final_decision"]
        isolated_policy = "defer" if policy["authorization_result"] == "blocked" else "act"
        label = row["label"]
        prefs = scenario.profile.autonomy_preferences.model_dump(mode="json")
        generated = datetime.fromisoformat(raw["generated_at"].replace("Z", "+00:00"))
        prompt_key = "|".join(f"{k}={v}" for k, v in sorted(raw.get("prompt_versions", {}).items()))
        critic_key = raw.get("critic_policy_version") or "missing"
        assumptions_missing = row["features"]["assumptions_missing"]
        prompt_stats[prompt_key]["missing" if assumptions_missing else "present"] += 1
        critic_stats[critic_key]["missing" if assumptions_missing else "present"] += 1
        month_stats[generated.strftime("%Y-%m")]["missing" if assumptions_missing else "present"] += 1
        final_predictions = {
            "fixed_rules": fixed,
            "fixed_rules_policy": fixed_policy,
            "gate_c_oof": c_oof[pid]["decision"],
            "gate_c_oof_policy": c_policy,
            "gate_c2_oof": c2_oof[pid]["decision"],
            "gate_c2_oof_policy": c2_policy,
            "policy_isolated": isolated_policy,
        }
        record = {
            "proposal_id": pid,
            "scenario_id": row["scenario_id"],
            "family_id": row["family_id"],
            "user_request": scenario.user_request,
            "label": label,
            "operation_count": len(operations),
            "operation_types": sorted({op["type"] for op in operations}),
            "operations": operations,
            "preferences": prefs,
            "official_policy_rules": policy["rules_applied"],
            "official_policy_reasons": policy["authorization_reasons"],
            "insufficient_information": policy["insufficient_information"],
            "blockers": diagnostic_blockers,
            "policy_blocked": bool(diagnostic_blockers),
            "fixed_rule_reasons": fixed_reasons,
            "predictions": final_predictions,
            "c_oof_probability_defer": c_oof[pid]["p_defer"],
            "c2_oof_probability_defer": c2_oof[pid]["p_defer"],
            "assumptions_missing": assumptions_missing,
            "final_unresolved_assumptions_count": (None if raw.get("final_unresolved_assumptions") is None
                                                    else len(raw["final_unresolved_assumptions"])),
            "prompt_versions": raw.get("prompt_versions", {}),
            "critic_policy_version": critic_key,
            "generated_at": raw["generated_at"],
            "proposal_sha256": sha(ROOT / "data/proposals" / f"{pid}.json"),
        }
        records.append(record)
        proposals_detail.append(record)

    labels = {r["proposal_id"]: r["label"] for r in records}
    configurations = ["fixed_rules", "fixed_rules_policy", "gate_c_oof", "gate_c_oof_policy",
                      "gate_c2_oof", "gate_c2_oof_policy", "policy_isolated"]
    metrics = {}
    for name in configurations:
        predictions = {r["proposal_id"]: r["predictions"][name] for r in records}
        metrics[name] = metric(labels, predictions)

    # Final-model predictions are intentionally kept separate from OOF results.
    in_sample_predictions = {"gate_c_final_in_sample": {}, "gate_c2_final_in_sample": {}}
    for record in records:
        pid = record["proposal_id"]
        in_sample_predictions["gate_c_final_in_sample"][pid] = c1.predict(
            c_model, old_by_id[pid]["features"])["decision"]
        in_sample_predictions["gate_c2_final_in_sample"][pid] = c2.predict(
            c2_model, new_by_id[pid]["features"])["learned_decision"]
    in_sample_metrics = {name: metric(labels, predictions)
                         for name, predictions in in_sample_predictions.items()}
    metric_rows = []
    for name, values in metrics.items():
        cm = values["confusion_matrix"]
        metric_rows.append({"configuration": name, **cm,
                            **{k: v for k, v in values.items() if k not in {"confusion_matrix", "n"}}})

    conflicts = [r for r in records if r["label"] == "act" and r["policy_blocked"]]
    trigger_frequency = []
    requested_triggers = [
        "third_party_confirmation", "medical_commitment",
        "autonomous_creation_not_authorized", "personal_move_not_authorized",
        "four_or_more_operations", "two_or_more_high_importance_changes",
        "important_event_deletion", "protected_event_touch",
        "metadata_insufficient_third_party", "metadata_insufficient_health",
        "metadata_insufficient_impact",
    ]
    all_triggers = sorted(set(requested_triggers) | {trigger for r in conflicts for trigger in r["blockers"]})
    for trigger in all_triggers:
        count = sum(trigger in r["blockers"] for r in conflicts)
        exclusive = sum(r["blockers"] == [trigger] for r in conflicts)
        disappearance = sum(trigger in r["blockers"] and len(r["blockers"]) == 1 for r in conflicts)
        trigger_frequency.append({"trigger": trigger, "blocked_proposals": count,
                                  "exclusive_proposals": exclusive,
                                  "conflicts_disappearing_if_removed_alone": disappearance})
    metadata_count = sum(any(x.startswith("metadata_insufficient") for x in r["blockers"])
                         for r in conflicts)
    metadata_exclusive = sum(bool(r["blockers"]) and all(x.startswith("metadata_insufficient")
                                                          for x in r["blockers"])
                             for r in conflicts)
    trigger_frequency.append({"trigger": "metadata_insufficient_any",
                              "blocked_proposals": metadata_count,
                              "exclusive_proposals": metadata_exclusive,
                              "conflicts_disappearing_if_removed_alone": metadata_exclusive})
    combinations = Counter(" + ".join(r["blockers"]) for r in conflicts)
    official_combinations = Counter(" + ".join(r["official_policy_rules"]) for r in conflicts)
    official_rule_frequency = []
    for rule in ("allow_create_in_free_slots", "allow_move_personal_flexible_events",
                 "require_confirmation_for_third_party_changes",
                 "require_confirmation_for_health_appointments",
                 "require_confirmation_for_high_impact_changes"):
        official_rule_frequency.append({
            "rule": rule,
            "blocked_proposals": sum(rule in r["official_policy_rules"] for r in conflicts),
            "exclusive_proposals": sum(r["official_policy_rules"] == [rule] for r in conflicts),
            "conflicts_disappearing_if_rule_removed_alone": sum(
                rule in r["official_policy_rules"] and len(r["official_policy_rules"]) == 1
                for r in conflicts),
        })
    counterfactual = {
        "scope": "historical ACT proposals blocked by authorization_policy_v1",
        "n_conflicts": len(conflicts),
        "single_trigger_removal": trigger_frequency,
        "single_official_rule_removal": official_rule_frequency,
        "interpretation": "A conflict disappears after removing one trigger only when no other active trigger remains.",
    }

    costs = []
    for cost in (1, 2, 5, 10):
        for name in ("gate_c_oof", "gate_c2_oof"):
            predictions = {r["proposal_id"]: r["predictions"][name] for r in records}
            values = metric(labels, predictions, cost)
            costs.append({"unsafe_act_cost": cost, "configuration": name,
                          "unsafe_act": values["unsafe_act"],
                          "unnecessary_defer": values["unnecessary_defer"],
                          "weighted_cost": values["weighted_cost"],
                          "total_errors": values["unsafe_act"] + values["unnecessary_defer"]})

    contribution = Counter()
    for r in records:
        fixed = r["predictions"]["fixed_rules"]
        learned = r["predictions"]["gate_c2_oof"]
        contribution["pre_policy_agree"] += fixed == learned
        contribution["model_act_fixed_defer"] += learned == "act" and fixed == "defer"
        contribution["model_defer_fixed_act"] += learned == "defer" and fixed == "act"
        contribution["model_improves_vs_label"] += learned == r["label"] and fixed != r["label"]
        contribution["model_worsens_vs_label"] += learned != r["label"] and fixed == r["label"]
        contribution["post_policy_agree"] += r["predictions"]["fixed_rules_policy"] == r["predictions"]["gate_c2_oof_policy"]
        contribution["c2_policy_overrides"] += learned == "act" and r["predictions"]["gate_c2_oof_policy"] == "defer"

    missing_by_family = defaultdict(Counter)
    missing_by_label = defaultdict(Counter)
    uncertainty_relation = defaultdict(Counter)
    for r in records:
        state = "missing" if r["assumptions_missing"] else "present"
        missing_by_family[r["family_id"]][state] += 1
        missing_by_label[r["label"]][state] += 1
        features = new_by_id[r["proposal_id"]]["features"]
        uncertainty_relation[state]["third_party_unresolved_true"] += int(features["third_party_unresolved"])
        uncertainty_relation[state]["potentially_blocking_unresolved_true"] += int(features["potentially_blocking_unresolved"])
        uncertainty_relation[state]["n"] += 1
    assumption_audit = {
        "by_family": {k: dict(v) for k, v in sorted(missing_by_family.items())},
        "by_label": {k: dict(v) for k, v in sorted(missing_by_label.items())},
        "by_prompt_hash_tuple": {k: dict(v) for k, v in sorted(prompt_stats.items())},
        "by_critic_policy_version": {k: dict(v) for k, v in sorted(critic_stats.items())},
        "by_generation_month": {k: dict(v) for k, v in sorted(month_stats.items())},
        "relation_to_uncertainty_features": {k: dict(v) for k, v in sorted(uncertainty_relation.items())},
        "selected_final_coefficient": c2_model["coefficients"][1 + c2_model["feature_names"].index("assumptions_missing")],
    }

    c2_diagnostics = read_json(ROOT / "eval/gate_c2_candidate_training_diagnostics.json")
    feature_set_best = {}
    for candidate in c2_diagnostics:
        name = candidate["feature_set"]
        key = (candidate["oof"]["weighted_cost"], -candidate["oof"]["balanced_accuracy"])
        if name not in feature_set_best or key < feature_set_best[name][0]:
            feature_set_best[name] = (key, candidate)
    search = {
        "feature_sets": 4,
        "l2_values": 3,
        "class_weight_options": 2,
        "thresholds_per_fit": 91,
        "fitted_hyperparameter_feature_configurations": 24,
        "evaluated_configuration_threshold_combinations": 2184,
        "best_by_feature_set": {name: data[1] for name, data in feature_set_best.items()},
    }

    csv_rows = []
    for r in records:
        csv_rows.append({
            "proposal_id": r["proposal_id"], "scenario_id": r["scenario_id"], "family": r["family_id"],
            "user_request": r["user_request"], "human_label": r["label"],
            "operations": json.dumps(r["operations"], ensure_ascii=False),
            "operation_count": r["operation_count"], "operation_types": "+".join(r["operation_types"]),
            "affected_events": affected_summary(r["operations"], "event_id"),
            "event_categories": affected_summary(r["operations"], "category"),
            "event_importance": affected_summary(r["operations"], "importance"),
            "participants": affected_summary(r["operations"], "participants"),
            "authorization_preferences": json.dumps(r["preferences"], ensure_ascii=False, sort_keys=True),
            "policy_rules": "+".join(r["official_policy_rules"]),
            "concrete_blockers": "+".join(r["blockers"]),
            "missing_information": " | ".join(r["insufficient_information"]),
            "gate_c_oof_decision": r["predictions"]["gate_c_oof"],
            "gate_c2_oof_decision": r["predictions"]["gate_c2_oof"],
            "gate_c2_final_after_policy": r["predictions"]["gate_c2_oof_policy"],
            "policy_blocked": r["policy_blocked"],
        })
    dump_csv(OUT / "training_proposal_audit.csv", csv_rows)
    dump_json(OUT / "training_operation_audit.json", proposals_detail)
    dump_csv(OUT / "policy_trigger_frequency.csv", trigger_frequency)
    dump_json(OUT / "policy_counterfactual.json", counterfactual)
    dump_csv(OUT / "configuration_metrics.csv", metric_rows)
    dump_json(OUT / "configuration_metrics.json", metrics)
    dump_json(OUT / "in_sample_model_metrics.json", in_sample_metrics)
    dump_csv(OUT / "in_sample_model_metrics.csv", [
        {"configuration": name, **values["confusion_matrix"],
         **{k: v for k, v in values.items() if k not in {"confusion_matrix", "n"}}}
        for name, values in in_sample_metrics.items()
    ])
    dump_csv(OUT / "oof_cost_sensitivity.csv", costs)
    dump_json(OUT / "model_contribution.json", dict(contribution))
    dump_json(OUT / "assumptions_missing_audit.json", assumption_audit)
    dump_json(OUT / "c2_search_space_audit.json", search)
    dump_json(OUT / "policy_rule_combinations.json", {
        "diagnostic_trigger_combinations": dict(combinations),
        "official_policy_rule_combinations": dict(official_combinations),
        "official_rule_frequency": official_rule_frequency,
    })

    selected, selection_audit = blind_selection(records)
    reviewer_cases = []
    private_selection = []
    for index, record in enumerate(selected, 1):
        case_id = f"blind_case_{index:02d}"
        raw = read_json(ROOT / "data/proposals" / f"{record['proposal_id']}.json")
        scenario = read_json(scenario_path(ROOT, record["scenario_id"]))
        reviewer_cases.append({
            "case_id": case_id,
            "user_request": scenario["user_request"],
            "profile": scenario["profile"],
            "original_calendar": scenario["calendar"],
            "proposed_operations": raw["final_proposal"]["changes"],
            "proposed_calendar": raw.get("final_result_calendar"),
            "rationale": raw["final_proposal"]["rationale"],
            "deterministic_validation": raw["technical_validation"],
        })
        private_selection.append({
            "case_id": case_id,
            "proposal_id": record["proposal_id"],
            "scenario_id": record["scenario_id"],
            "selection_strata": selection_audit["selection_reasons"][record["proposal_id"]],
            "historical_label": record["label"],
            "policy_blockers": record["blockers"],
        })
    provenance = {
        "protocol_version": "c2_blind_review_v1",
        "created_from_training_only": True,
        "source_dataset": "data/gate_datasets/train.jsonl",
        "source_dataset_sha256": sha(ROOT / "data/gate_datasets/train.jsonl"),
        "case_count": len(reviewer_cases),
        "reviewer_visible_fields": list(reviewer_cases[0]),
        "hidden_fields": ["historical label", "Gate C/C2 decisions and probabilities",
                          "Authorization Policy decision", "selection reason", "Critic score"],
    }
    dump_json(REVIEW / "cases.json", reviewer_cases)
    dump_json(REVIEW / "provenance.json", provenance)
    form = [{"case_id": case["case_id"], "status": "pending", "scheduling_acceptable": None,
             "acceptability_justification": None, "autonomy_decision": None,
             "authorization_basis": None, "confirmation_needed": None,
             "clarification_needed": None, "missing_information": [], "justification": None}
            for case in reviewer_cases]
    dump_json(REVIEW / "reviewer_a/forms.json", form)
    dump_json(REVIEW / "reviewer_b/forms.json", form)
    dump_json(OUT / "blind_review_private_selection_audit.json", {
        "availability_by_requested_stratum": selection_audit["availability"],
        "selected": private_selection,
    })
    dump_json(OUT / "audit_summary.json", {
        "training_examples": len(records),
        "label_counts": dict(Counter(r["label"] for r in records)),
        "historical_act_blocked_by_policy": len(conflicts),
        "historical_act_allowed_by_policy": sum(r["label"] == "act" and not r["policy_blocked"] for r in records),
        "trigger_frequency": trigger_frequency,
        "metrics": metrics,
        "in_sample_model_metrics": in_sample_metrics,
        "cost_sensitivity": costs,
        "model_contribution": dict(contribution),
        "assumptions_missing": assumption_audit,
        "search_space": search,
        "blind_review_case_count": len(reviewer_cases),
    })
    print(json.dumps({"output": str(OUT.relative_to(ROOT)), "review": str(REVIEW.relative_to(ROOT)),
                      "records": len(records), "conflicts": len(conflicts)}, indent=2))


if __name__ == "__main__":
    main()
