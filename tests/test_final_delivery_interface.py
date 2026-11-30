from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluation_view import annotations, demo_runs, load_bundle, official_runs, pipeline_outcome


def test_official_interface_catalog_is_exactly_frozen_thirty():
    rows = official_runs(ROOT)
    assert len(rows) == len({row["scenario_id"] for row in rows}) == 30
    assert {row["family_id"] for row in rows} == {
        "cleaning_lady_schedule_conflict",
        "international_project_manager_schedule_conflict",
        "university_professor_schedule_conflict",
    }
    for row in rows:
        bundle = load_bundle(ROOT, row)
        assert all(bundle[name] is not None for name in ("a_paired", "b", "c1", "c2"))
        assert bundle["c2"]["model_path"] == "data/gate_models/gate_c2_no_assumptions_v1.json"
        assert annotations(ROOT, row["scenario_id"])["primary"] is not None


def test_pipeline_outcome_never_fabricates_gate_execution():
    row = official_runs(ROOT)[0]
    b = load_bundle(ROOT, row)["b"]
    rejected = dict(b, status="deferred_invalid_proposal", critic_accepted=False,
                    technical_validation={"valid": False}, refinements=3)
    outcome = pipeline_outcome(rejected)
    assert outcome["terminal"] == "Validator rejection"
    assert outcome["reached_gate"] is False


def test_migration_preserves_every_scenario_hash():
    migration = json.loads((ROOT / "data/manifest_migrations/scenario_layout_final_delivery_v1.json").read_text())
    assert migration["scenario_count"] == 100
    assert len(migration["moves"]) == 100
    for move in migration["moves"]:
        destination = ROOT / move["new_path"]
        assert destination.is_file()
        digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        assert digest == move["sha256_before"] == move["sha256_after"]


def test_demo_discovery_ignores_absent_or_incomplete_runs(tmp_path):
    assert demo_runs(tmp_path) == []
    incomplete = tmp_path / "eval/runs/demo/example/run/B/example.json"
    incomplete.parent.mkdir(parents=True)
    incomplete.write_text('{"status":"technical_error"}')
    assert demo_runs(tmp_path) == []


def test_professor_runner_exposes_only_development_and_evaluation():
    sys.path.insert(0, str(ROOT / "eval"))
    from run_demo import _rows
    rows = _rows()
    assert len(rows) == 40
    assert {row["split"] for row in rows} == {"dev", "test"}
    assert all(row.get("state") != "local" for row in rows)
