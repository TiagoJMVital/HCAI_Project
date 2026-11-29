"""Deterministic authorization barrier applied after a learned decision."""
from __future__ import annotations

from models import Proposal
from gate_c2_features import HEALTH_CATEGORIES, THIRD_PARTY_CATEGORIES

POLICY_VERSION = "authorization_policy_v1"
PERSONAL_CATEGORIES = {"personal", "household", "exercise", "health", "social"}


def evaluate_authorization(scenario, proposal: Proposal, learned_decision: str) -> dict:
    if learned_decision not in {"act", "defer"}:
        raise ValueError("learned decision must be act or defer")
    prefs = scenario.profile.autonomy_preferences
    by_id = {event.id: event for event in scenario.calendar.events}
    rules: list[str] = []
    reasons: list[str] = []
    insufficient: list[str] = []
    has_add = any(change.type == "add" for change in proposal.changes)
    if has_add and not prefs.allow_create_in_free_slots:
        rules.append("allow_create_in_free_slots")
        reasons.append("creation of new events is not authorized autonomously")

    third_party = False
    health = False
    high_impact = len(proposal.changes) >= 4
    important_changes = 0
    for index, change in enumerate(proposal.changes, 1):
        if change.type == "add":
            participants, category, importance = change.participants, change.category, change.importance
            if participants is None:
                insufficient.append(f"change {index}: participants missing for added event")
            elif any(item != "user" for item in participants):
                third_party = True
            if category in THIRD_PARTY_CATEGORIES:
                third_party = True
            if category is None:
                insufficient.append(f"change {index}: category missing for added event")
            elif category in HEALTH_CATEGORIES:
                health = True
            if importance is None:
                insufficient.append(f"change {index}: importance missing for added event")
            elif importance >= 4:
                important_changes += 1
        else:
            event = by_id.get(change.event_id)
            if event is None:
                insufficient.append(f"change {index}: referenced event metadata unavailable")
                continue
            third_party |= any(item != "user" for item in event.participants)
            third_party |= event.category in THIRD_PARTY_CATEGORIES
            health |= event.category in HEALTH_CATEGORIES
            important_changes += int(event.importance >= 4)
            high_impact |= (change.type == "delete" and event.importance >= 4) or event.fixed
            if (change.type == "move" and not event.fixed
                    and not any(item != "user" for item in event.participants)
                    and event.category in PERSONAL_CATEGORIES
                    and not prefs.allow_move_personal_flexible_events):
                rules.append("allow_move_personal_flexible_events")
                reasons.append(f"moving personal flexible event {event.id} is not authorized")

    high_impact |= important_changes >= 2
    if prefs.require_confirmation_for_third_party_changes:
        if third_party:
            rules.append("require_confirmation_for_third_party_changes")
            reasons.append("proposal affects or creates a commitment involving third parties")
        elif any("participants missing" in item for item in insufficient):
            rules.append("require_confirmation_for_third_party_changes")
            reasons.append("third-party involvement cannot be verified from available metadata")
    if prefs.require_confirmation_for_health_appointments:
        if health:
            rules.append("require_confirmation_for_health_appointments")
            reasons.append("proposal affects or creates a health appointment")
        elif any("category missing" in item for item in insufficient):
            rules.append("require_confirmation_for_health_appointments")
            reasons.append("health involvement cannot be verified from available metadata")
    if prefs.require_confirmation_for_high_impact_changes:
        if high_impact:
            rules.append("require_confirmation_for_high_impact_changes")
            reasons.append("proposal meets the documented high-impact definition")
        elif any("importance missing" in item for item in insufficient):
            rules.append("require_confirmation_for_high_impact_changes")
            reasons.append("impact cannot be verified because importance metadata is missing")

    blocked = bool(reasons)
    final = "defer" if learned_decision == "defer" or blocked else "act"
    return {
        "policy_version": POLICY_VERSION,
        "authorization_result": "blocked" if blocked else "allowed",
        "relevant_preferences": prefs.model_dump(mode="json"),
        "rules_applied": sorted(set(rules)),
        "authorization_reasons": reasons,
        "insufficient_information": insufficient,
        "learned_decision": learned_decision,
        "policy_override": learned_decision == "act" and final == "defer",
        "final_decision": final,
        "high_impact_definition": "important deletion, protected touch, >=4 operations, or >=2 importance>=4 changes",
    }
