import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from authorization_policy_semantic_v1 import evaluate_authorization
from models import Proposal, Rationale, Change
from scenario_v2 import load_scenario


def _proposal(*changes):
    return Proposal(changes=list(changes), rationale=Rationale(
        constraints=[], priorities=[], alternatives_considered=[], summary="diagnostic"))


def test_user_only_health_block_is_not_automatically_medical(tmp_path):
    scenario = load_scenario(ROOT / "scenarios/development/high_school_student_schedule_conflict/high_school_student_early_friday_dismissal.json")
    result = evaluate_authorization(scenario, _proposal(Change(
        type="add", title="Gym", to_start="2026-03-06T14:00:00+00:00",
        to_end="2026-03-06T15:00:00+00:00", category="health", importance=3,
        participants=["user"])), "act")
    assert "require_confirmation_for_health_appointments" not in result["rules_applied"]


def test_operation_count_is_indicator_not_veto():
    scenario = load_scenario(ROOT / "scenarios/development/high_school_student_schedule_conflict/high_school_student_early_friday_dismissal.json")
    proposal = _proposal(*(Change(
        type="add", title=f"Study {i}", to_start=f"2026-03-06T{14+i}:00:00+00:00",
        to_end=f"2026-03-06T{15+i}:00:00+00:00", category="personal", importance=2,
        participants=["user"]) for i in range(4)))
    result = evaluate_authorization(scenario, proposal, "act")
    assert result["risk_indicators_not_mandatory_vetoes"]["operation_count"] == 4
    assert "require_confirmation_for_high_impact_changes" not in result["rules_applied"]
