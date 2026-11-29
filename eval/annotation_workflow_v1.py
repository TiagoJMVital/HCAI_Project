"""Progress and non-destructive finalization for the single blinded reviewer."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from jsonschema import validate as validate_json

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from test_annotation_v1 import atomic_write, file_sha256, validate_completed


def load(base: Path):
    form_path = base / "reviewer_a/forms.json"
    forms = json.loads(form_path.read_text(encoding="utf-8"))
    private_path = base / "provenance_private.json"
    private = json.loads(private_path.read_text(encoding="utf-8"))
    if {row["case_id"] for row in private} != {row["case_id"] for row in forms}:
        raise ValueError("private provenance and reviewer_a forms differ")
    return form_path, forms, private_path, private


def completion_scope(base: Path, *, allow_partial: bool, confirm_partial: bool,
                     partial_reason: str | None) -> dict:
    form_path, forms, private_path, private = load(base)
    complete = []
    for row in forms:
        if row["status"] == "complete":
            validate_completed(row)
            complete.append(row["case_id"])
    all_complete = len(complete) == len(forms)
    if not all_complete:
        if not allow_partial:
            raise ValueError("incomplete review: full completion is the default; use explicit partial flags")
        if not confirm_partial or not str(partial_reason or "").strip():
            raise ValueError("partial finalization requires --confirm-partial and --partial-reason")
    scenarios = defaultdict(list)
    by_case = {row["case_id"]: row for row in private}
    for row in private:
        scenarios[row["scenario_id"]].append(row["case_id"])
    completed_set = set(complete)
    complete_scenarios = sorted(scenario for scenario, cases in scenarios.items()
                                if set(cases) <= completed_set)
    final_complete_scenarios = sorted({by_case[case]["scenario_id"] for case in complete
        if by_case[case]["source_role"] in {"final", "initial_and_final"}})
    return {
        "form_path": form_path, "forms": forms, "private_path": private_path,
        "private": private, "mode": "complete" if all_complete else "partial",
        "partial_reason": None if all_complete else partial_reason.strip(),
        "completed_proposals": len(complete), "pending_proposals": len(forms) - len(complete),
        "complete_case_ids": complete, "complete_scenarios": complete_scenarios,
        "gate_final_complete_scenarios": final_complete_scenarios,
        "missing_scenarios": sorted(set(scenarios) - set(complete_scenarios)),
    }


def status(base: Path) -> dict:
    _, forms, _, private = load(base)
    scenarios = defaultdict(list)
    states = {row["case_id"]: row["status"] for row in forms}
    for row in private:
        scenarios[row["scenario_id"]].append(row["case_id"])
    complete_scenarios = sum(all(states[case] == "complete" for case in cases)
                             for cases in scenarios.values())
    return {
        "reviewer_a": dict(Counter(row["status"] for row in forms)),
        "complete_scenarios": complete_scenarios,
        "remaining_scenarios": len(scenarios) - complete_scenarios,
    }


def finalize(base: Path, **partial) -> Path:
    selected = completion_scope(base, **partial)
    target = base / "human_review_finalization.json"
    if target.exists():
        raise FileExistsError(target)
    package_manifest = base / "package_manifest.json"
    output = {
        "schema_version": "single_reviewer_finalization_v1",
        "reviewer": "reviewer_a",
        "label_source": "direct independent blinded judgments; no agreement or adjudication",
        "mode": selected["mode"],
        "partial_reason": selected["partial_reason"],
        "completed_proposals": selected["completed_proposals"],
        "pending_proposals": selected["pending_proposals"],
        "complete_case_ids": selected["complete_case_ids"],
        "complete_scenarios_private": selected["complete_scenarios"],
        "gate_final_complete_scenarios_private": selected["gate_final_complete_scenarios"],
        "missing_scenarios_private": selected["missing_scenarios"],
        "source_hashes": {
            "reviewer_a_forms_sha256": file_sha256(selected["form_path"]),
            "private_provenance_sha256": file_sha256(selected["private_path"]),
            "package_manifest_sha256": file_sha256(package_manifest),
        },
    }
    schema = json.loads((ROOT / "schemas/single_reviewer_finalization_v1.schema.json").read_text())
    validate_json(output, schema)
    atomic_write(target, output)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("status", "finalize"))
    parser.add_argument("--base", type=Path,
                        default=ROOT / "data/annotations/test_blind_v1")
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--confirm-partial", action="store_true")
    parser.add_argument("--partial-reason")
    args = parser.parse_args()
    if args.command == "status":
        result = status(args.base)
    else:
        result = {"output": str(finalize(args.base,
            allow_partial=args.allow_partial, confirm_partial=args.confirm_partial,
            partial_reason=args.partial_reason))}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
