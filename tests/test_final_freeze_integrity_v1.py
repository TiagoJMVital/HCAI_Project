import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"eval")]

from derive_frozen_test_gates_v1 import technical_dry_run
from frozen_test_b_v1 import MANIFEST_PATH,canonical_bytes,frozen_source_paths,load_and_verify


def test_frozen_b_inventory_covers_exactly_30_verified_sources():
    frozen=load_and_verify(ROOT)
    assert frozen["run_count"]==len(frozen["runs"])==30
    assert [row["scenario_id"] for row in frozen["runs"]]==sorted(
        row["scenario_id"] for row in frozen["runs"])
    assert len(frozen_source_paths(ROOT))==30
    assert len(frozen["aggregate_sha256"])==64


def test_canonical_serialization_is_stable_and_documented():
    assert canonical_bytes({"é":2,"a":1})==b'{"a":1,"\xc3\xa9":2}'
    frozen=json.loads((ROOT/MANIFEST_PATH).read_text())
    assert "sort_keys=true" in frozen["hash_methodology"]["structured_values"]


def test_technical_dry_run_exercises_contract_without_disclosure():
    result=technical_dry_run(frozen_source_paths(ROOT))
    assert result["test_b_sources"]==30
    assert result["model_and_dataset_hashes_verified"] is True
    assert result["compatibility_errors"]==[]
    assert result["predictions_disclosed"] is False
    assert result["probabilities_disclosed"] is False
    assert result["policy_outputs_computed"] is False
    serialized=json.dumps(result).lower()
    assert "defer_probability" not in serialized and "act_probability" not in serialized


def test_freeze_commit_pathspec_excludes_sensitive_and_temporary_paths():
    paths=(ROOT/"eval/audits/final_gate_selection_2026-11-28/frozen_component_paths.txt").read_text().splitlines()
    assert paths
    forbidden=(".env",".venv/","keys.txt","__pycache__/",".pytest_cache/")
    assert not [path for path in paths if path==".env" or path.startswith(forbidden)]
    assert not [path for path in paths if any(token in path.lower() for token in ("credential","secret","api_key","apikey"))]
