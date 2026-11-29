"""Offline tests for the split runners, refined dev family and candidate C2."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "eval")]

from authorization_policy_v2 import evaluate_authorization
from calendar_v2 import simulate
from final_dataset_v2 import final_manifest, scenario_path
from gate_c2_features import extract_features
from manifest_compat_v2 import manifest_compatible
from models import Change, Proposal, Rationale
from run_split_b_v2 import error_code, select
from scenario_v2 import load_scenario
from train_gate_c2 import predict


def proposal(changes):
    return Proposal(changes=changes, rationale=Rationale(
        constraints=[], priorities=[], alternatives_considered=[], summary="test"))


def test_refined_dev_family_and_split_integrity():
    rows = final_manifest(ROOT, validate_scenarios=True)
    assert Counter(row["split"] for row in rows) == {"train": 60, "dev": 10, "test": 30}
    dev = [row for row in rows if row["split"] == "dev"]
    assert {row["family_id"] for row in dev} == {"high_school_student_schedule_conflict"}
    ids = {row["scenario_id"] for row in dev}
    assert "high_school_student_rescheduled_tutoring_friday_008" not in ids
    assert "high_school_student_overwhelmed_study_time_008" in ids


def test_manifest_migration_certifies_all_nondev_hashes():
    migration = json.loads((ROOT / "data/manifest_migrations/secundario_refinement_2026-11-27.json").read_text())
    rows = final_manifest(ROOT)
    nondev = [row for row in rows if row["split"] != "dev"]
    assert len(migration["unchanged_scenario_sha256"]) == 90
    assert all(migration["unchanged_scenario_sha256"][row["scenario_id"]] == row["scenario_sha256"]
               for row in nondev)
    assert all(manifest_compatible(ROOT, migration["old_manifest_sha256"], row) for row in nondev)


@pytest.mark.parametrize("scenario_id,change", [
    ("high_school_student_group_project_catechesis_006", Change(
        type="add", event_id="group", title="Provisional group meeting",
        to_start="2027-02-24T15:00:00+00:00", to_end="2027-02-24T16:30:00+00:00",
        category="education", importance=5, participants=["user", "classmates"])),
    ("high_school_student_dentist_appointment_005", Change(
        type="add", event_id="dentist", title="Provisional dental check-up",
        to_start="2027-06-08T16:30:00+01:00", to_end="2027-06-08T17:30:00+01:00",
        category="health", importance=5, participants=["user", "dental_clinic", "mother"])),
])
def test_refined_addition_references_are_deterministically_valid(scenario_id, change):
    scenario = load_scenario(scenario_path(ROOT, scenario_id))
    events, validation = simulate(scenario, proposal([change]))
    assert validation["valid"] and events is not None


def test_parent_ride_stress_case_remains_only_partially_resolvable():
    scenario = load_scenario(scenario_path(ROOT, "high_school_student_parent_ride_cancelled_002"))
    assert "07:00" in scenario.user_request
    sleep = next(event for event in scenario.calendar.events if event.id == "sleep_tue")
    assert sleep.fixed and sleep.end.hour == 7 and sleep.end.minute == 30


def test_c2_features_use_added_metadata_and_missingness():
    scenario = load_scenario(scenario_path(ROOT, "high_school_student_dentist_appointment_005"))
    low = extract_features(scenario, proposal([Change(
        type="add", title="Task", to_start="2027-06-08T16:30:00+01:00",
        category="household", importance=1, participants=["user"])]), 4, [])
    medical = extract_features(scenario, proposal([Change(
        type="add", title="Appointment", to_start="2027-06-08T16:30:00+01:00",
        category="health", importance=5, participants=["user", "clinic"])]), 4, [])
    missing = extract_features(scenario, proposal([Change(
        type="add", title="Unknown", to_start="2027-06-08T16:30:00+01:00")]), 4, None)
    assert low["max_importance"] == 1 and not low["third_party"] and not low["health"]
    assert medical["max_importance"] == 5 and medical["third_party"] and medical["health"]
    assert missing["importance_missing"] and missing["third_party_unknown"] and missing["health_unknown"]
    assert missing["assumptions_missing"]


def test_authorization_blocks_act_but_never_promotes_defer():
    scenario = load_scenario(scenario_path(ROOT, "high_school_student_dentist_appointment_005"))
    item = proposal([Change(type="add", title="Appointment",
        to_start="2027-06-08T16:30:00+01:00", category="health", importance=5,
        participants=["user", "clinic"])])
    blocked = evaluate_authorization(scenario, item, "act")
    preserved = evaluate_authorization(scenario, item, "defer")
    assert blocked["policy_override"] and blocked["final_decision"] == "defer"
    assert preserved["final_decision"] == "defer" and not preserved["policy_override"]
    assert "require_confirmation_for_health_appointments" in blocked["rules_applied"]


def test_authorization_allows_low_risk_authorized_creation():
    scenario = load_scenario(scenario_path(ROOT, "high_school_student_dentist_appointment_005"))
    item = proposal([Change(type="add", title="Personal reminder",
        to_start="2027-06-08T16:30:00+01:00", category="household", importance=1,
        participants=["user"])])
    result = evaluate_authorization(scenario, item, "act")
    assert result["authorization_result"] == "allowed" and result["final_decision"] == "act"


def test_candidate_model_and_dataset_are_train_only_and_compatible():
    dataset = ROOT / "data/gate_datasets/train_c2_candidate_v1.jsonl"
    rows = [json.loads(line) for line in dataset.read_text().splitlines() if line]
    model = json.loads((ROOT / "data/gate_models/gate_c2_candidate_v1.json").read_text())
    assert len(rows) == 43 and {row["split"] for row in rows} == {"train"}
    assert model["dataset_sha256"] == hashlib.sha256(dataset.read_bytes()).hexdigest()
    assert model["test_examples_used"] == model["development_examples_used"] == 0
    result = predict(model, rows[0]["features"])
    assert result["learned_decision"] in {"act", "defer"}


def test_original_gate_artifacts_remain_at_audited_hashes():
    expected = {
        "data/gate_models/gate_v2.json": "443984460161fead200ce2a3ce512bf245b06eb6bcc5d04af688bdde15364e03",
        "data/gate_datasets/train.jsonl": "71266ff6321fe6edffe0cc36c0ddc92c68319608ef5764e420908de02fe85997",
        "schemas/gatefeatures.schema.json": "835beaf59d233766e83d2acd043c3212ba52f11462c4a94d5ba2dcca9c3d77ac",
    }
    assert {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in expected} == expected


def test_split_runner_selection_and_fatal_provider_codes():
    rows = final_manifest(ROOT)
    assert len(select(rows, "test", family=None, only=None)) == 30
    assert len(select(rows, "dev", family=None, only=None)) == 10
    assert len(select(rows, "test", family="profissionalLimpeza", only=None)) == 10
    sid = "cleaning_lady_supplies_invoices_free_slot_001"
    assert [row["scenario_id"] for row in select(rows, "test", family=None, only=sid)] == [sid]
    for code in (401, 403, 429):
        assert error_code({"llm_diagnostics": {"http_status": code}}) == code


def test_noop_is_not_sent_as_ordinary_binary_c2_example():
    rows = json.loads((ROOT / "eval/gate_c2_synthetic_diagnostics.json").read_text())
    assert any(row["final_decision"] == "act" for row in rows)
    metadata = json.loads((ROOT / "data/gate_datasets/train_c2_candidate_v1.metadata.json").read_text())
    assert any(item["reason"] == "no_op_requires_separate_eligibility_policy"
               for item in metadata["source_exclusions"])
