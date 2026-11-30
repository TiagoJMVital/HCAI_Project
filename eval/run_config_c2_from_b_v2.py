"""Apply candidate C2 and authorization ablations to a persisted B result offline."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from authorization_policy_v2 import evaluate_authorization  # noqa: E402
from authorization_policy_semantic_v1 import evaluate_authorization as evaluate_semantic_authorization  # noqa: E402
from benchmark_v2 import atomic_json  # noqa: E402
from calendar_v2 import simulate  # noqa: E402
from final_dataset_v2 import combined_manifest, scenario_path  # noqa: E402
from gate_c2_features import FEATURE_CONTRACT, extract_features  # noqa: E402
from gate_dataset_v2 import features as original_features  # noqa: E402
from models import Proposal  # noqa: E402
from rules import rule_based_decision  # noqa: E402
from run_completion_v2 import validate_completed_b_integrity  # noqa: E402
from run_paths_v2 import resolve_run_reference, run_result_path  # noqa: E402
from scenario_v2 import load_scenario  # noqa: E402
from train_gate_c2 import predict as predict_c2  # noqa: E402
from train_gate_v2 import predict as predict_original  # noqa: E402


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def derive(root: Path, source_reference: Path, *, model_path: Path,
           output_path: Path | None = None) -> Path:
    source_path = resolve_run_reference(root, source_reference)
    source_raw = source_path.read_bytes(); source = json.loads(source_raw)
    validate_completed_b_integrity(source)
    row = next(row for row in combined_manifest(root) if row["scenario_id"] == source["scenario_id"])
    scenario_file = scenario_path(root, source["scenario_id"])
    if sha(scenario_file) != source["scenario_sha256"]:
        raise ValueError("B scenario hash differs from active scenario")
    scenario = load_scenario(scenario_file)
    model = json.loads(model_path.read_text(encoding="utf-8"))
    dataset = root / model.get("dataset_path", "data/gate_datasets/train_c2_candidate_v1.jsonl")
    if model["dataset_sha256"] != sha(dataset):
        raise ValueError("candidate C2 model is stale against its training dataset")
    output = output_path or run_result_path(
        root, source["scenario_id"], source["run_id"], "C2", manifest_row=row)
    if output.exists():
        raise FileExistsError(output)
    record = {"schema_version":"2.0","configuration":"C2","status":"gate_not_run",
              "scenario_id":source["scenario_id"],"family":source["family"],
              "profile_id":source["profile_id"],"split":source["split"],"run_id":source["run_id"],
              "experiment_id":source.get("experiment_id"),"repeat_index":source.get("repeat_index",0),
              "generated_at":datetime.now(timezone.utc).isoformat(),
              "source_b_path":str(source_path.relative_to(root)),"source_b_sha256":hashlib.sha256(source_raw).hexdigest(),
              "scenario_sha256":source["scenario_sha256"],"model_path":str(model_path.relative_to(root)),
              "model_sha256":sha(model_path),"model_status":model["status"],
              "feature_contract":model.get("feature_contract", FEATURE_CONTRACT),"features":None,"preprocessed_vector":None,
              "learned_decision":None,"p_act":None,"p_defer":None,"threshold":model["decision_threshold"],
              "authorization_result":None,"authorization_reasons":[],"policy_override":False,
              "final_decision":None,"ablations":{},"gate_not_run_reason":None}
    if source["status"] != "proposal_ready" or source.get("critic_accepted") is not True:
        record["gate_not_run_reason"] = "B did not produce an eligible Critic-accepted proposal"
    else:
        proposal=Proposal.model_validate(source["final_proposal"])
        events,validation=simulate(scenario,proposal)
        if not validation["valid"]: raise ValueError("B proposal fails deterministic replay")
        if not proposal.changes:
            record.update(status="no_change", gate_not_run_reason="empty accepted proposal requires NO_CHANGE review")
        else:
            improved=extract_features(scenario,proposal,source["final_score"],
                                      source.get("final_unresolved_assumptions"))
            learned=predict_c2(model,improved)
            policy=evaluate_authorization(scenario,proposal,learned["learned_decision"])
            original_model_path=root/"data/gate_models/gate_v2.json"
            original_model=json.loads(original_model_path.read_text())
            old=predict_original(original_model,original_features(scenario,proposal,source["final_score"]))
            fixed,reasons=rule_based_decision(proposal,scenario.calendar.events,validation["violations"])
            old_policy=evaluate_authorization(scenario,proposal,old["decision"])
            fixed_policy=evaluate_authorization(scenario,proposal,fixed)
            semantic_improved=evaluate_semantic_authorization(
                scenario,proposal,learned["learned_decision"])
            semantic_old=evaluate_semantic_authorization(scenario,proposal,old["decision"])
            semantic_fixed=evaluate_semantic_authorization(scenario,proposal,fixed)
            record.update(status="gate_decision_ready",features=improved,
                          preprocessed_vector=learned["vector"],learned_decision=learned["learned_decision"],
                          p_act=learned["p_act"],p_defer=learned["p_defer"],threshold=learned["threshold"],
                          authorization_result=policy["authorization_result"],
                          authorization_reasons=policy["authorization_reasons"],policy_override=policy["policy_override"],
                          final_decision=policy["final_decision"],authorization_policy=policy,
                          ablations={
                              "original_gate_without_policy":old["decision"],
                              "original_gate_with_policy":old_policy["final_decision"],
                              "improved_gate_without_policy":learned["learned_decision"],
                              "improved_gate_with_policy":policy["final_decision"],
                              "fixed_rules_without_policy":fixed,"fixed_rule_reasons":reasons,
                              "fixed_rules_with_policy":fixed_policy["final_decision"],
                              "original_gate_with_semantic_policy":semantic_old["final_decision"],
                              "improved_gate_with_semantic_policy":semantic_improved["final_decision"],
                              "fixed_rules_with_semantic_policy":semantic_fixed["final_decision"],
                          })
    atomic_json(output,record); return output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-b",type=Path,required=True)
    parser.add_argument("--model",type=Path,default=ROOT/"data/gate_models/gate_c2_no_assumptions_v1.json")
    args=parser.parse_args(); print(derive(ROOT,args.from_b,model_path=args.model))


if __name__=="__main__": main()
