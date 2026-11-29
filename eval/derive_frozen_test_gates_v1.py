"""Technically verify or derive frozen C1/C2 from the frozen test B inventory."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "eval")]

from calendar_v2 import simulate
from final_dataset_v2 import scenario_path
from frozen_test_b_v1 import MANIFEST_PATH, frozen_source_paths, load_and_verify
from gate_c2_features import extract_features
from gate_dataset_v2 import features as c1_features
from models import Proposal
from run_completion_v2 import validate_completed_b_integrity
from run_config_c_from_b_v2 import derive_c
from run_config_c2_from_b_v2 import derive as derive_c2
from scenario_v2 import load_scenario
from train_gate_c2 import predict as predict_c2
from train_gate_v2 import predict as predict_c1
from jsonschema import Draft202012Validator

EXPECTED_MODEL_SHA256 = {
    "C1": "443984460161fead200ce2a3ce512bf245b06eb6bcc5d04af688bdde15364e03",
    "C2": "35d58d87d988e9dd0161cea1eee63af4bdc25eccf380ce31fa62ddbee3e57050",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def technical_dry_run(items: list[Path]) -> dict:
    c1_path = ROOT / "data/gate_models/gate_v2.json"
    c2_path = ROOT / "data/gate_models/gate_c2_no_assumptions_v1.json"
    c1 = json.loads(c1_path.read_text()); c2 = json.loads(c2_path.read_text())
    c1_dataset = ROOT / "data/gate_datasets/train.jsonl"
    c2_dataset = ROOT / c2["dataset_path"]
    compatibility_errors = []
    if sha(c1_path) != EXPECTED_MODEL_SHA256["C1"]:
        compatibility_errors.append("C1 model hash mismatch")
    if sha(c2_path) != EXPECTED_MODEL_SHA256["C2"]:
        compatibility_errors.append("C2 model hash mismatch")
    if sha(c1_dataset) != c1["dataset_sha256"]:
        compatibility_errors.append("C1 dataset hash mismatch")
    if sha(c2_dataset) != c2["dataset_sha256"]:
        compatibility_errors.append("C2 dataset hash mismatch")
    for schema_path in (ROOT / "schemas/gatefeatures.schema.json",
                        ROOT / "schemas/gatefeatures_c2_candidate.schema.json"):
        try:
            Draft202012Validator.check_schema(json.loads(schema_path.read_text()))
        except Exception as exc:
            compatibility_errors.append(f"invalid frozen schema {schema_path.name}: {exc}")
    statuses = Counter(); technical = Counter(); inference_contracts = Counter()
    for path in items:
        try:
            source = json.loads(path.read_text(encoding="utf-8"))
            validate_completed_b_integrity(source)
            statuses[source["status"]] += 1
            proposal = Proposal.model_validate(source["final_proposal"])
            scenario = load_scenario(scenario_path(ROOT, source["scenario_id"]))
            events, validation = simulate(scenario, proposal)
            if validation["valid"]: technical["valid_final_proposal"] += 1
            else: technical["invalid_final_proposal"] += 1
            if not proposal.changes:
                technical["empty_or_no_change"] += 1
                technical["change_count_zero"] += 1
            if source["status"] == "deferred_critic_threshold":
                technical["critic_rejected"] += 1
            if source["status"] == "deferred_invalid_proposal":
                technical["validator_rejected"] += 1
            if source.get("final_unresolved_assumptions") is None:
                technical["missing_assumptions_metadata"] += 1
            if source.get("experiment_id") == "end_to_end_smoke_test_2026-11-27":
                technical["completed_smoke_sources"] += 1
            eligible = (source["status"] == "proposal_ready"
                        and source.get("critic_accepted") is True
                        and validation["valid"] and bool(proposal.changes))
            if eligible:
                # Exercise the real frozen feature and inference contracts, but never
                # emit, compare, persist or inspect decisions/probabilities here.
                predict_c1(c1, c1_features(scenario, proposal, source["final_score"]))
                predict_c2(c2, extract_features(scenario, proposal, source["final_score"],
                                                source.get("final_unresolved_assumptions")))
                inference_contracts["eligible_contracts_exercised"] += 1
            else:
                inference_contracts["ineligible_without_gate_inference"] += 1
        except Exception as exc:
            compatibility_errors.append(f"{path.relative_to(ROOT)}: {type(exc).__name__}: {exc}")
    frozen = load_and_verify(ROOT)
    return {
        "mode": "structural_technical_only",
        "frozen_b_manifest": str(MANIFEST_PATH),
        "frozen_b_manifest_sha256": sha(ROOT / MANIFEST_PATH),
        "frozen_b_aggregate_sha256": frozen["aggregate_sha256"],
        "test_b_sources": len(items),
        "terminal_status_counts": dict(sorted(statuses.items())),
        "technical_case_counts": dict(sorted(technical.items())),
        "inference_contract_counts": dict(sorted(inference_contracts.items())),
        "model_and_dataset_hashes_verified": not compatibility_errors,
        "compatibility_errors": compatibility_errors,
        "predictions_disclosed": False,
        "probabilities_disclosed": False,
        "policy_outputs_computed": False,
        "llm_calls": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--confirm-frozen", action="store_true")
    args = parser.parse_args()
    items = frozen_source_paths(ROOT)
    if args.dry_run:
        print(json.dumps(technical_dry_run(items), indent=2))
        return
    summary = {"c1_created": 0, "c1_existing": 0,
               "c2_created": 0, "c2_existing": 0}
    for source in items:
        try:
            derive_c(ROOT, source, model_path=ROOT / "data/gate_models/gate_v2.json")
            summary["c1_created"] += 1
        except FileExistsError:
            summary["c1_existing"] += 1
        try:
            derive_c2(ROOT, source,
                      model_path=ROOT / "data/gate_models/gate_c2_no_assumptions_v1.json")
            summary["c2_created"] += 1
        except FileExistsError:
            summary["c2_existing"] += 1
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
