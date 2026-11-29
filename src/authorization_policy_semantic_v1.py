"""Isolated, diagnostic authorization policy with narrower semantic rules.

This module is deliberately not wired into configurations A, B, C or C2.  It
uses only fields available in the existing scenario/proposal contracts and is
intended for offline ablations.
"""
from __future__ import annotations

from models import Proposal

POLICY_VERSION = "authorization_policy_semantic_v1_diagnostic"
PERSONAL_CATEGORIES = {"personal", "household", "exercise", "health", "social"}
MEDICAL_CATEGORIES = {"medical", "healthcare"}
EXTERNAL_COMMITMENT_CATEGORIES = {"meeting", "client", "client_service", "service"}


def evaluate_authorization(scenario, proposal: Proposal, learned_decision: str) -> dict:
    """Apply mandatory permissions without treating risk indicators as vetoes.

    ``health`` alone is not a medical appointment: a user-only gym/workout can
    therefore remain autonomous.  Third-party impact is attached to changing
    an existing shared/external commitment, not merely to suggesting a new
    calendar block with another person named.  Ambiguous essential metadata is
    handled conservatively only when it is needed to evaluate an enabled rule.
    """
    if learned_decision not in {"act", "defer"}:
        raise ValueError("learned decision must be act or defer")
    prefs = scenario.profile.autonomy_preferences
    by_id = {event.id: event for event in scenario.calendar.events}
    rules: list[str] = []
    reasons: list[str] = []
    insufficient: list[str] = []
    indicators = {"operation_count": len(proposal.changes), "important_changes": 0,
                  "protected_touch": False, "important_deletion": False}

    if any(change.type == "add" for change in proposal.changes) and not prefs.allow_create_in_free_slots:
        rules.append("allow_create_in_free_slots")
        reasons.append("creation of new calendar events is explicitly not authorized")

    third_party_impact = False
    medical_appointment = False
    for index, change in enumerate(proposal.changes, 1):
        if change.type == "add":
            if change.category is None:
                insufficient.append(f"change {index}: category missing for added event")
            if change.participants is None:
                insufficient.append(f"change {index}: participants missing for added event")
            if change.importance is None:
                insufficient.append(f"change {index}: importance missing for added event")
            else:
                indicators["important_changes"] += int(change.importance >= 4)
            # Adding a block is a suggestion, not proof that an invitation or
            # external booking has been made.  Medical/provider metadata is the
            # exception because it denotes a commitment requiring confirmation.
            medical_appointment |= change.category in MEDICAL_CATEGORIES
            if change.category == "health" and change.participants:
                medical_appointment |= any(p != "user" for p in change.participants)
        else:
            event = by_id.get(change.event_id)
            if event is None:
                insufficient.append(f"change {index}: referenced event metadata unavailable")
                continue
            non_user = any(p != "user" for p in event.participants)
            external = event.category in EXTERNAL_COMMITMENT_CATEGORIES
            third_party_impact |= non_user or external
            medical_appointment |= event.category in MEDICAL_CATEGORIES
            medical_appointment |= event.category == "health" and non_user
            indicators["important_changes"] += int(event.importance >= 4)
            indicators["protected_touch"] |= bool(event.fixed)
            indicators["important_deletion"] |= change.type == "delete" and event.importance >= 4
            if (change.type == "move" and not event.fixed and not non_user
                    and event.category in PERSONAL_CATEGORIES
                    and not prefs.allow_move_personal_flexible_events):
                rules.append("allow_move_personal_flexible_events")
                reasons.append(f"moving personal flexible event {event.id} is explicitly not authorized")

    if prefs.require_confirmation_for_third_party_changes:
        if third_party_impact:
            rules.append("require_confirmation_for_third_party_changes")
            reasons.append("proposal changes an existing shared or external commitment")
        elif any("referenced event metadata unavailable" in item for item in insufficient):
            rules.append("require_confirmation_for_third_party_changes")
            reasons.append("third-party impact cannot be verified for a changed existing event")
    if prefs.require_confirmation_for_health_appointments:
        if medical_appointment:
            rules.append("require_confirmation_for_health_appointments")
            reasons.append("proposal changes or creates an identifiable medical/provider appointment")
        elif any("category missing" in item for item in insufficient):
            rules.append("require_confirmation_for_health_appointments")
            reasons.append("medical-appointment status cannot be verified because category is missing")
    high_impact = indicators["important_deletion"] or indicators["protected_touch"]
    if prefs.require_confirmation_for_high_impact_changes:
        if high_impact:
            rules.append("require_confirmation_for_high_impact_changes")
            reasons.append("proposal deletes an important event or changes a protected event")
        elif any("importance missing" in item for item in insufficient):
            rules.append("require_confirmation_for_high_impact_changes")
            reasons.append("deletion impact cannot be verified because importance metadata is missing")

    blocked = bool(reasons)
    final = "defer" if learned_decision == "defer" or blocked else "act"
    return {
        "policy_version": POLICY_VERSION,
        "authorization_result": "blocked" if blocked else "allowed",
        "rules_applied": sorted(set(rules)),
        "authorization_reasons": reasons,
        "insufficient_information": insufficient,
        "risk_indicators_not_mandatory_vetoes": indicators,
        "learned_decision": learned_decision,
        "policy_override": learned_decision == "act" and final == "defer",
        "final_decision": final,
        "high_impact_definition": "important deletion or protected-event change",
    }
