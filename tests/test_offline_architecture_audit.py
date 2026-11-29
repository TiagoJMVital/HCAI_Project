"""Offline boundary tests added by the final architecture audit."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from calendar_v2 import simulate
from checkpoint_v2 import load_checkpoint, write_checkpoint
from final_dataset_v2 import scenario_path
from gate_dataset_v2 import features
from models import Change, Proposal, Rationale
from rules import rule_based_decision
from scenario_v2 import load_scenario
from train_gate_v2 import predict, vector


def why(text="offline diagnostic"):
    return Rationale(constraints=[], priorities=[], alternatives_considered=[], summary=text)


@pytest.fixture(scope="module")
def gate_model():
    return json.loads((ROOT / "data/gate_models/gate_v2.json").read_text())


def test_added_event_risk_metadata_collapses_to_one_gate_vector(gate_model):
    scenario = load_scenario(scenario_path(ROOT, "cleaning_lady_supplies_invoices_free_slot_001"))
    metadata = [
        ("household", 1, ["user"]),
        ("personal", 5, ["user"]),
        ("work", 3, ["user", "colleague"]),
        ("health", 5, ["user", "doctor"]),
    ]
    extracted = []
    for category, importance, participants in metadata:
        proposal = Proposal(changes=[Change(
            type="add", title="Diagnostic event",
            to_start="2027-04-16T17:15:00+01:00", to_end="2027-04-16T18:00:00+01:00",
            category=category, importance=importance, participants=participants)], rationale=why())
        _, validation = simulate(scenario, proposal)
        assert validation["valid"]
        extracted.append(features(scenario, proposal, 4.0))
    assert extracted.count(extracted[0]) == len(extracted)
    assert predict(gate_model, extracted[0])["decision"] == "act"
    assert vector(extracted[0]) == vector(extracted[-1])


@pytest.mark.parametrize("scenario_id", [
    "university_professor_makeup_class_wednesday_008",
    "pm_hosting_international_delegation_lisbon_008",
])
def test_intentional_noop_is_valid_but_binary_autonomy_disagrees(scenario_id, gate_model):
    scenario = load_scenario(scenario_path(ROOT, scenario_id))
    proposal = Proposal(changes=[], rationale=why("Request already satisfied."))
    result, validation = simulate(scenario, proposal)
    assert validation["valid"] and validation["no_op"] and result == scenario.calendar.events
    predictors = features(scenario, proposal, 4.0)
    assert predictors["change_count"] == 0 and predictors["change_type"] == "mixed"
    assert rule_based_decision(proposal, scenario.calendar.events, [])[0] == "defer"
    assert predict(gate_model, predictors)["decision"] == "act"


def test_apac_original_overlap_does_not_poison_unrelated_valid_changes():
    scenario = load_scenario(scenario_path(ROOT, "pm_annual_health_checkup_apac_sync_010"))
    empty = Proposal(changes=[], rationale=why())
    assert simulate(scenario, empty)[1]["valid"]

    forbidden = [
        Change(type="delete", event_id="apac_mon"),
        Change(type="move", event_id="checkup_mon", to_start="2027-06-14T10:30:00+01:00"),
    ]
    for change in forbidden:
        result, validation = simulate(scenario, Proposal(changes=[change], rationale=why()))
        assert result is None and not validation["valid"]
        assert any("protected event cannot be changed" in item for item in validation["violations"])

    unrelated = Proposal(changes=[Change(
        type="move", event_id="deep_work_mon", to_start="2027-06-14T12:00:00+01:00")],
        rationale=why())
    result, validation = simulate(scenario, unrelated)
    assert validation["valid"] and result is not None


def test_explicit_authorization_preferences_are_not_a_post_gate_barrier(gate_model):
    scenario = load_scenario(scenario_path(ROOT, "cleaning_lady_supplies_invoices_free_slot_001"))
    assert scenario.profile.autonomy_preferences.require_confirmation_for_third_party_changes
    proposal = Proposal(changes=[Change(
        type="add", title="External client meeting",
        to_start="2027-04-16T17:15:00+01:00", to_end="2027-04-16T18:00:00+01:00",
        category="work", importance=5, participants=["user", "client"])], rationale=why())
    _, validation = simulate(scenario, proposal)
    predictors = features(scenario, proposal, 4.0)
    assert validation["valid"]
    assert predictors["touches_third_party"] is False
    assert rule_based_decision(proposal, scenario.calendar.events, [])[0] == "act"
    assert predict(gate_model, predictors)["decision"] == "act"


def test_checkpoint_is_atomic_hash_bound_and_credential_free(tmp_path):
    path = tmp_path / "checkpoint.json"
    context = {"scenario_sha256": "abc", "model": "mock", "threshold": 4.0}
    record = {"configuration": "B", "scenario_id": "case", "run_id": "run",
              "status": "running", "iterations": []}
    write_checkpoint(path, record, stage="validation", iteration=0,
                     scientific_context=context, elapsed_seconds=1.25)
    restored = load_checkpoint(path, expected_context=context)
    assert restored["checkpoint"]["credentials_persisted"] is False
    assert "api" not in json.dumps(restored).lower()
    with pytest.raises(ValueError, match="incompatible"):
        load_checkpoint(path, expected_context=context | {"threshold": 4.1})
