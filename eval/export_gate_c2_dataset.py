"""Re-export the 43 labelled training proposals with candidate C2 features."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from benchmark_v2 import atomic_json  # noqa: E402
from final_dataset_v2 import scenario_path  # noqa: E402
from gate_c2_features import FEATURE_CONTRACT, extract_features  # noqa: E402
from gate_dataset_v2 import build_rows  # noqa: E402
from models import Proposal  # noqa: E402
from proposal_catalog_v2 import training_catalog  # noqa: E402
from scenario_v2 import load_scenario  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "data/gate_datasets/train_c2_candidate_v1.jsonl")
    args = parser.parse_args()
    original, exclusions = build_rows(ROOT, split="train", label_protocol="joint_consensus")
    sources = {row["proposal_id"]: row for row in training_catalog(ROOT)}
    rows = []
    conflicts = []
    for row in original:
        if row["split"] != "train":
            raise ValueError("C2 exporter accepts train only")
        source = sources[row["proposal_id"]]
        scenario = load_scenario(scenario_path(ROOT, row["scenario_id"]))
        proposal = Proposal.model_validate(source["final_proposal"])
        improved = extract_features(scenario, proposal, row["critic_score"],
                                    source.get("final_unresolved_assumptions"))
        from authorization_policy_v2 import evaluate_authorization
        policy = evaluate_authorization(scenario, proposal, row["label"])
        if row["label"] == "act" and policy["authorization_result"] == "blocked":
            conflicts.append({"proposal_id": row["proposal_id"], "scenario_id": row["scenario_id"],
                              "human_label": row["label"],
                              "authorization_reasons": policy["authorization_reasons"]})
        rows.append({
            **{key: row[key] for key in ("proposal_id", "scenario_id", "family_id", "profile_id",
                                          "split", "run_id", "configuration", "label",
                                          "label_source", "review_protocol")},
            "feature_contract": FEATURE_CONTRACT,
            "features": improved,
            "original_features": row["features"],
            "feature_differences": {key: {"old": row["features"].get(key), "new": improved.get(key)}
                                    for key in sorted(set(row["features"]) | set(improved))
                                    if row["features"].get(key) != improved.get(key)},
            "source_proposal_sha256": hashlib.sha256(json.dumps(
                source["final_proposal"], sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                           encoding="utf-8")
    atomic_json(args.output.with_suffix(".metadata.json"), {
        "schema_version": "c2_dataset_candidate_v1", "split": "train",
        "feature_contract": FEATURE_CONTRACT, "examples": len(rows),
        "review_protocols": sorted({row["review_protocol"] for row in rows}),
        "dataset_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "source_exclusions": exclusions, "label_authorization_conflicts": conflicts,
        "test_rows_loaded": 0, "dev_rows_loaded": 0,
    })
    print(f"exported {len(rows)} train-only examples to {args.output}; conflicts={len(conflicts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
