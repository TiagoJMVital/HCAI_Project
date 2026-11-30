"""Create the single prespecified C2 ablation without assumptions_missing.

No feature-set, regularization, class-weight or threshold search is performed.
The selected C2-v1 settings are reused verbatim and development/test data are
never read.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src")]
from benchmark_v2 import atomic_json
import train_gate_c2 as c2

SOURCE = ROOT / "data/gate_datasets/train_c2_candidate_v1.jsonl"
DATASET = ROOT / "data/gate_datasets/train_c2_no_assumptions_v1.jsonl"
MODEL = ROOT / "data/gate_models/gate_c2_no_assumptions_v1.json"
NAMES = ("change_count_log", "max_importance", "importance_missing",
         "third_party", "third_party_unknown", "health", "health_unknown",
         "moves_event", "deletes_event", "third_party_unresolved",
         "potentially_blocking_unresolved")


def main() -> None:
    rows = [json.loads(line) for line in SOURCE.read_text(encoding="utf-8").splitlines() if line]
    clean = []
    for row in rows:
        item = dict(row)
        item["features"] = dict(row["features"])
        original = item["features"].pop("assumptions_missing")
        item["feature_contract"] = "GateFeaturesC2NoAssumptionsV1"
        item["provenance"] = {"assumptions_missing": original,
                              "source_dataset": str(SOURCE.relative_to(ROOT))}
        clean.append(item)
    payload = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in clean)
    DATASET.write_text(payload, encoding="utf-8")
    dataset_sha = hashlib.sha256(DATASET.read_bytes()).hexdigest()
    scored, folds = c2.oof(clean, NAMES, l2=.1, balanced=True)
    result = c2.metrics(scored, .44)
    weights = c2.fit(clean, NAMES, l2=.1, balanced=True)
    model = {
        "schema_version": "c2_no_assumptions_model_v1",
        "status": "candidate_prespecified_ablation_not_frozen",
        "model_type": "deterministic_logistic_regression",
        "positive_label": "defer",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(DATASET.relative_to(ROOT)),
        "dataset_sha256": dataset_sha,
        "source_dataset_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "training_examples": len(clean),
        "feature_contract": "GateFeaturesC2NoAssumptionsV1",
        "feature_names": list(NAMES),
        "feature_order": ["intercept", *NAMES],
        "coefficients": weights,
        "decision_threshold": .44,
        "training_config": {"l2": .1, "balanced_class_weights": True,
                            "epochs": 4000, "learning_rate": .2,
                            "threshold_source": "preserved_from_c2_candidate_v1",
                            "hyperparameter_search": False},
        "grouped_oof": {"method": "leave_one_family_out", "folds": folds,
                        "metrics": result},
        "selection_data": "train_grouped_oof_only; fixed ablation settings",
        "development_examples_used": 0,
        "test_examples_used": 0,
    }
    atomic_json(MODEL, model)
    print(json.dumps({"dataset": str(DATASET), "model": str(MODEL),
                      "oof": result}, indent=2))


if __name__ == "__main__":
    main()
