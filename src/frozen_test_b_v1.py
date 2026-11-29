"""Deterministic inventory and verification of the 30 frozen test B runs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from final_dataset_v2 import final_manifest, scenario_path
from run_catalog_v2 import runs
from run_completion_v2 import (B_COMPLETED_STATUSES, completed_b_integrity_issues,
                               validate_completed_b_integrity)
from scenario_v2 import load_scenario

MANIFEST_PATH = Path("eval/audits/final_gate_selection_2026-11-28/frozen_test_b_runs_v1.json")


def canonical_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def value_sha256(value) -> str | None:
    return None if value is None else hashlib.sha256(canonical_bytes(value)).hexdigest()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select_current_runs(root: Path) -> list[dict]:
    selected = []
    for row in sorted((item for item in final_manifest(root) if item["split"] == "test"),
                      key=lambda item: item["scenario_id"]):
        compatible = [run for run in runs(root, scenario_id=row["scenario_id"], configuration="B")
                      if run.get("status") in B_COMPLETED_STATUSES
                      and not completed_b_integrity_issues(run)
                      and run.get("_scenario_hash_matches")]
        if not compatible:
            raise RuntimeError(f"no compatible B result: {row['scenario_id']}")
        selected.append(compatible[0])
    if len(selected) != 30:
        raise ValueError(f"expected 30 frozen B runs, found {len(selected)}")
    return selected


def _entry(root: Path, run: dict, artifact_path: str) -> dict:
    artifact = root / artifact_path
    scenario = load_scenario(scenario_path(root, run["scenario_id"]))
    original_calendar = [event.model_dump(mode="json") for event in scenario.calendar.events]
    iterations = run["iterations"]
    initial_calendar = iterations[0].get("result_calendar") if iterations else None
    final_calendar = run.get("final_result_calendar")
    return {
            "scenario_id": run["scenario_id"],
            "experiment_id": run.get("experiment_id"),
            "run_id": run["run_id"],
            "artifact_path": artifact_path,
            "artifact_sha256": file_sha256(artifact),
            "initial_proposal_sha256": value_sha256(run.get("initial_proposal")),
            "final_proposal_sha256": value_sha256(run.get("final_proposal")),
            "original_calendar_sha256": value_sha256(original_calendar),
            "initial_result_calendar_sha256": value_sha256(initial_calendar),
            "final_result_calendar_sha256": value_sha256(final_calendar),
            "iteration_result_calendar_sha256": [
                value_sha256(item.get("result_calendar")) for item in iterations
            ],
            "terminal_status": run["status"],
    }


def inventory(root: Path) -> dict:
    entries = [_entry(root, run, run["_path"]) for run in select_current_runs(root)]
    aggregate = hashlib.sha256(canonical_bytes(entries)).hexdigest()
    return {
        "schema_version": "frozen_test_b_runs_v1",
        "hash_methodology": {
            "artifact": "SHA-256 of the original file bytes",
            "structured_values": "SHA-256 of UTF-8 canonical JSON with sort_keys=true, separators=(',', ':'), ensure_ascii=false; null when unavailable",
            "aggregate": "SHA-256 of the canonical JSON array of the 30 entries in scenario_id order",
        },
        "run_count": len(entries),
        "aggregate_sha256": aggregate,
        "runs": entries,
    }


def load_and_verify(root: Path, manifest_path: Path | None = None) -> dict:
    path = root / (manifest_path or MANIFEST_PATH)
    frozen = json.loads(path.read_text(encoding="utf-8"))
    entries = frozen.get("runs")
    expected_ids = sorted(row["scenario_id"] for row in final_manifest(root)
                          if row["split"] == "test")
    if (frozen.get("schema_version") != "frozen_test_b_runs_v1"
            or not isinstance(entries, list) or len(entries) != 30
            or [row.get("scenario_id") for row in entries] != expected_ids):
        raise ValueError("invalid frozen test B inventory scope")
    aggregate = hashlib.sha256(canonical_bytes(entries)).hexdigest()
    if aggregate != frozen.get("aggregate_sha256"):
        raise ValueError("frozen test B aggregate hash mismatch")
    for expected in entries:
        artifact_path = expected["artifact_path"]
        artifact = root / artifact_path
        if not artifact.is_file() or file_sha256(artifact) != expected["artifact_sha256"]:
            raise ValueError(f"frozen B artifact hash mismatch: {expected['scenario_id']}")
        run = json.loads(artifact.read_text(encoding="utf-8"))
        validate_completed_b_integrity(run)
        if (run.get("scenario_id") != expected["scenario_id"]
                or run.get("run_id") != expected["run_id"]
                or run.get("experiment_id") != expected["experiment_id"]):
            raise ValueError(f"frozen B identity mismatch: {expected['scenario_id']}")
        if _entry(root, run, artifact_path) != expected:
            raise ValueError(f"frozen B structured hash mismatch: {expected['scenario_id']}")
    return frozen


def frozen_source_paths(root: Path, manifest_path: Path | None = None) -> list[Path]:
    frozen = load_and_verify(root, manifest_path)
    return [root / row["artifact_path"] for row in frozen["runs"]]
