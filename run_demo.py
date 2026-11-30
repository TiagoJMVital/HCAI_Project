"""Run one frozen HCAI architecture experiment and publish it to New Experiments."""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "eval")]

from derive_a_paired_v2 import derive as derive_a_paired
from final_dataset_v2 import combined_manifest, manifest_sha256, scenario_path
from llm import get_provider
from pipeline_b import CriticSettings
from run_completion_v2 import TechnicalRunError, archive_technical_failure, validate_completed_b_integrity
from run_config_b_v2 import run_one
from run_config_c_from_b_v2 import derive_c
from run_config_c2_from_b_v2 import derive as derive_c2
from scenario_v2 import load_scenario

DEMO_ROOT = ROOT / "eval/runs/demo"


def _rows() -> list[dict]:
    return sorted((row for row in combined_manifest(ROOT)
                   if row["split"] in {"dev", "test"} and row.get("state") != "local"),
                  key=lambda row: (row["split"], row["family_id"], row["scenario_id"]))


def _row(scenario_id: str) -> dict:
    row = next((item for item in _rows() if item["scenario_id"] == scenario_id), None)
    if row is None:
        raise ValueError(
            f"scenario_id is not available for professor-run experiments: {scenario_id}; "
            "choose a development or evaluation scenario from --list-scenarios")
    load_scenario(scenario_path(ROOT, scenario_id))
    return row


def _destination(scenario_id: str, run_id: str, configuration: str) -> Path:
    return DEMO_ROOT / scenario_id / run_id / configuration / f"{scenario_id}.json"


def import_b(source: Path) -> Path:
    source = source.resolve()
    record = json.loads(source.read_text(encoding="utf-8"))
    validate_completed_b_integrity(record)
    _row(record["scenario_id"])
    target = _destination(record["scenario_id"], record["run_id"], "B")
    if target.exists():
        if target.read_bytes() != source.read_bytes():
            raise ValueError(f"run identity collision at {target}")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return target


def derive_offline(b_path: Path) -> dict[str, Path]:
    b = json.loads(b_path.read_text(encoding="utf-8"))
    outputs = {"B": b_path}
    targets = {
        "A-paired": _destination(b["scenario_id"], b["run_id"], "A_paired"),
        "C1": _destination(b["scenario_id"], b["run_id"], "C"),
        "C2": _destination(b["scenario_id"], b["run_id"], "C2"),
    }
    if not targets["A-paired"].exists():
        derive_a_paired(b_path, root=ROOT, output_path=targets["A-paired"], require_frozen=False)
    outputs["A-paired"] = targets["A-paired"]
    if not targets["C1"].exists():
        derive_c(ROOT, b_path, model_path=ROOT / "data/gate_models/gate_v2.json",
                 output_path=targets["C1"])
    outputs["C1"] = targets["C1"]
    if not targets["C2"].exists():
        derive_c2(ROOT, b_path,
                  model_path=ROOT / "data/gate_models/gate_c2_no_assumptions_v1.json",
                  output_path=targets["C2"])
    outputs["C2"] = targets["C2"]
    return outputs


def _print_summary(outputs: dict[str, Path]) -> None:
    b = json.loads(outputs["B"].read_text(encoding="utf-8"))
    a = json.loads(outputs["A-paired"].read_text(encoding="utf-8"))
    c1 = json.loads(outputs["C1"].read_text(encoding="utf-8"))
    c2 = json.loads(outputs["C2"].read_text(encoding="utf-8"))
    print(f"Completed: {b['scenario_id']} · run {b['run_id']}")
    print(f"B terminal status: {b['status']} · refinements: {b['refinements']}")
    print(f"A-paired: {a.get('decision') or 'ineligible'}")
    print(f"B fixed rules: {b.get('decision') or 'ineligible'}")
    print(f"C1: {c1.get('decision') or c1.get('status')}"
          f" · P(DEFER)={c1.get('defer_probability')} · threshold={c1.get('threshold')}")
    print(f"C2: {c2.get('learned_decision') or c2.get('status')}"
          f" · P(DEFER)={c2.get('p_defer')} · threshold={c2.get('threshold')}")
    print(f"Published to New Experiments: {outputs['B'].parent.parent}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--scenario-id")
    action.add_argument("--list-scenarios", action="store_true")
    action.add_argument("--import-b", type=Path, help="import a completed B run and finish offline derivations")
    parser.add_argument("--dry-run", action="store_true", help="validate selection without provider calls or writes")
    parser.add_argument("--resume", type=Path, metavar="CHECKPOINT", help="resume a compatible B checkpoint")
    args = parser.parse_args()
    if args.list_scenarios:
        for row in _rows():
            print(f"{row['scenario_id']}\t{row['split']}\t{row['family_id']}")
        return
    if args.import_b:
        if args.dry_run:
            record = json.loads(args.import_b.read_text(encoding="utf-8"))
            validate_completed_b_integrity(record); _row(record["scenario_id"])
            print(f"Ready to import completed B run {record['run_id']} for {record['scenario_id']}")
            return
        _print_summary(derive_offline(import_b(args.import_b)))
        return
    try:
        row = _row(args.scenario_id)
    except ValueError as exc:
        parser.error(str(exc))
    if args.dry_run:
        print(json.dumps({"scenario_id": args.scenario_id, "split": row["split"],
                          "family_id": row["family_id"], "scenario_path": str(scenario_path(ROOT, args.scenario_id).relative_to(ROOT)),
                          "destination": "eval/runs/demo/<scenario_id>/<unique_run_id>",
                          "provider_calls": 0}, indent=2))
        return
    proposer = get_provider(role="PROPOSER")
    critic = get_provider(role="CRITIC", provider=proposer.name)
    try:
        b_path = run_one(
            ROOT, args.scenario_id, proposer, critic, CriticSettings(),
            experiment_id="post_evaluation_demo", resume_checkpoint=args.resume,
            manifest_row=row, scenario_path=scenario_path(ROOT, args.scenario_id),
            dataset_manifest_sha256=manifest_sha256(ROOT), output_root=DEMO_ROOT)
    except TechnicalRunError as exc:
        evidence = archive_technical_failure(ROOT, exc.record)
        print(f"NOT IMPORTED — {exc}\nTechnical evidence: {evidence}", file=sys.stderr)
        checkpoint = (ROOT / "eval/checkpoints" / args.scenario_id /
                      str(exc.record.get("run_id") or "unknown") / "B/checkpoint.json")
        if checkpoint.is_file():
            print(f"Resume with: python run_demo.py --scenario-id {args.scenario_id} --resume {checkpoint.relative_to(ROOT)}", file=sys.stderr)
        raise SystemExit(2) from None
    try:
        outputs = derive_offline(b_path)
    except Exception as exc:
        print(f"B completed and was preserved at {b_path}", file=sys.stderr)
        print(f"Offline derivation/import failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        print(f"Resume without provider calls: python run_demo.py --import-b {b_path}", file=sys.stderr)
        raise SystemExit(3) from None
    _print_summary(outputs)


if __name__ == "__main__":
    main()
