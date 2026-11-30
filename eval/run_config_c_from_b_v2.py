"""Apply the frozen learned gate to an existing B result without any LLM call."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from benchmark_v2 import atomic_json  # noqa: E402
from calendar_v2 import simulate  # noqa: E402
from critic import RESULT_CALENDAR_VERSION, final_calendar_view  # noqa: E402
from final_dataset_v2 import combined_manifest, scenario_path  # noqa: E402
from gate_dataset_v2 import features  # noqa: E402
from models import Proposal  # noqa: E402
from rules import rule_based_decision  # noqa: E402
from run_completion_v2 import validate_completed_b_integrity  # noqa: E402
from run_paths_v2 import path_identity, resolve_run_reference, run_result_path  # noqa: E402
from scenario_v2 import load_scenario  # noqa: E402
from train_gate_v2 import predict  # noqa: E402


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _initial_fixed_rules_diagnostic(scenario, raw_proposal: dict) -> dict:
    proposal = Proposal.model_validate(raw_proposal)
    result_events, validation = simulate(scenario, proposal)
    decision, reasons = rule_based_decision(
        proposal, scenario.calendar.events, validation["violations"])
    return {
        "interpretation": "initial_B_proposal_with_A_fixed_rules; not an independent A run",
        "proposal": raw_proposal,
        "validation": validation,
        "result_calendar": (final_calendar_view(
            result_events, proposal,
            original_ids={event.id for event in scenario.calendar.events},
            timezone=scenario.profile.timezone, version=RESULT_CALENDAR_VERSION)
            if result_events is not None and validation["valid"] else None),
        "decision": decision,
        "reasons": reasons or ["regras fixas permitem act"],
    }


def derive_c(root: Path, source_reference: Path, *, model_path: Path,
             output_path: Path | None = None) -> Path:
    started = time.monotonic()
    source_path = resolve_run_reference(root, source_reference)
    source_raw = source_path.read_bytes()
    source = json.loads(source_raw)
    path_identity(root, source_path, source)
    validate_completed_b_integrity(source)
    if source.get("configuration") != "B":
        raise ValueError("configuration C requires a completed B source")

    row = next((entry for entry in combined_manifest(root)
                if entry["scenario_id"] == source["scenario_id"]), None)
    if row is None:
        raise ValueError("B scenario is absent from the current manifest")
    current_scenario_path = scenario_path(root, source["scenario_id"])
    if _sha256(current_scenario_path) != source.get("scenario_sha256"):
        raise ValueError("B source scenario differs from the current scenario")
    scenario = load_scenario(current_scenario_path)
    model = json.loads(model_path.read_text(encoding="utf-8"))
    dataset_path = root / "data" / "gate_datasets" / "train.jsonl"
    if _sha256(dataset_path) != model.get("dataset_sha256"):
        raise ValueError("gate model is stale against its recorded training dataset")

    output = output_path or run_result_path(
        root, source["scenario_id"], source["run_id"], "C", manifest_row=row)
    if output.exists():
        raise FileExistsError(f"configuration C result already exists: {output}")
    record = {
        "schema_version": "2.0",
        "configuration": "C",
        "scenario_id": source["scenario_id"],
        "family": source["family"],
        "profile_id": source["profile_id"],
        "split": source["split"],
        "run_id": source["run_id"],
        "experiment_id": source.get("experiment_id"),
        "repeat_index": source.get("repeat_index", 0),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_b_path": str(source_path.relative_to(root)),
        "source_b_sha256": hashlib.sha256(source_raw).hexdigest(),
        "scenario_sha256": source["scenario_sha256"],
        "gate_model_path": str(model_path.relative_to(root)),
        "gate_model_sha256": _sha256(model_path),
        "gate_training_dataset_sha256": model["dataset_sha256"],
        "gate_feature_contract": "GateFeaturesV2",
        "gate_feature_schema_sha256": _sha256(root / "schemas" / "gatefeatures.schema.json"),
        "initial_proposal_fixed_rules_diagnostic": _initial_fixed_rules_diagnostic(
            scenario, source["initial_proposal"]),
        "final_proposal": source.get("final_proposal"),
        "final_result_calendar": source.get("final_result_calendar"),
        "critic_status": source.get("status"),
        "critic_accepted": source.get("critic_accepted"),
        "critic_score": source.get("final_score"),
        "critic_iterations": source.get("iterations"),
        "fixed_rule_decision": source.get("decision"),
        "fixed_rule_reasons": source.get("reasons"),
        "features": None,
        "preprocessed_vector": None,
        "defer_probability": None,
        "act_probability": None,
        "threshold": model["decision_threshold"],
        "decision": None,
        "status": "gate_not_run",
        "gate_not_run_reason": None,
    }
    if (source.get("status") != "proposal_ready" or source.get("critic_accepted") is not True
            or not source.get("technical_validation", {}).get("valid")):
        record["gate_not_run_reason"] = "B proposal did not pass validation and Critic acceptance"
    else:
        proposal = Proposal.model_validate(source["final_proposal"])
        events, validation = simulate(scenario, proposal)
        rebuilt = final_calendar_view(
            events, proposal, original_ids={event.id for event in scenario.calendar.events},
            timezone=scenario.profile.timezone, version=source["result_calendar_version"])
        if not validation["valid"] or rebuilt != source["final_result_calendar"]:
            raise ValueError("B final proposal/calendar differs from deterministic replay")
        predictors = features(scenario, proposal, source["final_score"])
        prediction = predict(model, predictors)
        from train_gate_v2 import vector
        record.update(
            status="gate_decision_ready",
            features=predictors,
            preprocessed_vector=vector(predictors),
            defer_probability=prediction["defer_probability"],
            act_probability=1.0 - prediction["defer_probability"],
            threshold=prediction["threshold"],
            decision=prediction["decision"],
        )
    record["seconds"] = round(time.monotonic() - started, 3)
    atomic_json(output, record)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Run frozen configuration C from an existing B result")
    parser.add_argument("--from-b", required=True, type=Path)
    parser.add_argument("--model", type=Path, default=ROOT / "data/gate_models/gate_v2.json")
    args = parser.parse_args()
    output = derive_c(ROOT, args.from_b, model_path=args.model)
    record = json.loads(output.read_text(encoding="utf-8"))
    print(f"{output}: {record['status']}; decision={record['decision']}")


if __name__ == "__main__":
    main()
