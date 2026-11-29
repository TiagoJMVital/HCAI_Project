"""Candidate C2 features with explicit metadata-presence signals."""
from __future__ import annotations

import math

from models import Proposal

FEATURE_CONTRACT = "GateFeaturesC2CandidateV1"
THIRD_PARTY_CATEGORIES = {"client", "client_service", "service", "meeting"}
HEALTH_CATEGORIES = {"health", "medical", "healthcare"}


def _third_party(participants: list[str] | None, category: str | None) -> tuple[bool, bool]:
    if participants is None:
        return (category in THIRD_PARTY_CATEGORIES, category not in THIRD_PARTY_CATEGORIES)
    return (any(item != "user" for item in participants)
            or category in THIRD_PARTY_CATEGORIES, False)


def extract_features(scenario, proposal: Proposal, critic_score: float,
                     unresolved_assumptions: list[dict] | None = None) -> dict:
    by_id = {event.id: event for event in scenario.calendar.events}
    importance_values: list[int] = []
    importance_missing = False
    third_party = False
    third_party_unknown = False
    health = False
    health_unknown = False
    for change in proposal.changes:
        if change.type == "add":
            if change.importance is None:
                importance_missing = True
            else:
                importance_values.append(change.importance)
            present, unknown = _third_party(change.participants, change.category)
            third_party |= present
            third_party_unknown |= unknown
            if change.category is None:
                health_unknown = True
            else:
                health |= change.category in HEALTH_CATEGORIES
        else:
            event = by_id.get(change.event_id)
            if event is None:
                importance_missing = third_party_unknown = health_unknown = True
                continue
            importance_values.append(event.importance)
            present, unknown = _third_party(event.participants, event.category)
            third_party |= present
            third_party_unknown |= unknown
            health |= event.category in HEALTH_CATEGORIES
    types = {change.type for change in proposal.changes}
    return {
        "critic_score": float(critic_score),
        "change_count": len(proposal.changes),
        "change_count_log": math.log1p(len(proposal.changes)),
        "max_importance": max(importance_values, default=3),
        "importance_missing": importance_missing or not importance_values,
        "third_party": third_party,
        "third_party_unknown": third_party_unknown and not third_party,
        "health": health,
        "health_unknown": health_unknown and not health,
        "adds_event": "add" in types,
        "moves_event": "move" in types,
        "deletes_event": "delete" in types,
        "assumptions_missing": unresolved_assumptions is None,
        "third_party_unresolved": any(item.get("verification_source") == "third_party"
                                      for item in (unresolved_assumptions or [])),
        "potentially_blocking_unresolved": any(item.get("potential_impact") == "potentially_blocking"
                                                for item in (unresolved_assumptions or [])),
    }

