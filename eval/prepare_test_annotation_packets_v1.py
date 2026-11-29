"""Prepare blinded initial/final review packets after the final freeze.

The validation/dry-run modes never persist test packets. The confirmed mode
creates review inputs only and never calls a model, computes a Gate decision,
or creates a human label.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "eval")]

from calendar_v2 import simulate
from final_dataset_v2 import final_manifest, scenario_path
from frozen_test_b_v1 import MANIFEST_PATH, load_and_verify
from models import Proposal
from run_catalog_v2 import runs
from run_completion_v2 import B_COMPLETED_STATUSES, completed_b_integrity_issues
from scenario_v2 import load_scenario
from test_annotation_v1 import (assert_public_packet_blinded, atomic_write,
                                blank_review, file_sha256)

SCENARIO_ORDER_SEED = 20261129
INTERNAL_ORDER_SEEDS = {"reviewer_a": 20261130}
PROVENANCE_PATTERNS = (
    (re.compile(r"\bcritic(?:'s)?\b", re.I), "quality assessment"),
    (re.compile(r"\bfeedback\b", re.I), "quality considerations"),
    (re.compile(r"\b(?:iteration|revision)\s*#?\d+\b", re.I), "current proposal"),
    (re.compile(r"\b(?:initial|final)\s+proposal\b", re.I), "proposal"),
    (re.compile(r"\b(?:this|the)\s+revision\b", re.I), "this proposal"),
    (re.compile(r"\brevised\s+proposal\b", re.I), "proposal"),
    (re.compile(r"\bconfiguration\s+(?:A|B|C1?|C2)\b", re.I), "proposal"),
    (re.compile(r"\bA-paired\b", re.I), "proposal"),
)


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def neutral_id(scenario_id: str, role: str, protocol: str = "test_blind_v1") -> str:
    digest = hashlib.sha256(f"{protocol}|{scenario_id}|{role}".encode()).hexdigest()
    return "blind_case_" + digest[:12]


def blind_proposal(raw: dict | None) -> tuple[dict | None, int]:
    """Remove provenance markers from rationale only; operations are untouched."""
    if raw is None:
        return None, 0
    result = copy.deepcopy(raw)
    redactions = 0

    def clean(value):
        nonlocal redactions
        if isinstance(value, str):
            for pattern, replacement in PROVENANCE_PATTERNS:
                value, count = pattern.subn(replacement, value)
                redactions += count
            return value
        if isinstance(value, list):
            return [clean(item) for item in value]
        if isinstance(value, dict):
            return {key: clean(item) for key, item in value.items()}
        return value

    result["rationale"] = clean(result.get("rationale") or {})
    serialized = canonical(result["rationale"])
    if re.search(r"\bcritic\b|\bfeedback\b|\biteration\s*#?\d+\b|"
                 r"\bconfiguration\s+(?:A|B|C1?|C2)\b|\bA-paired\b", serialized, re.I):
        raise ValueError("rationale provenance marker survived blinding")
    return result, redactions


def reviewer_orders(private: list[dict]) -> dict[str, list[str]]:
    by_scenario: dict[str, list[str]] = {}
    for row in private:
        by_scenario.setdefault(row["scenario_id"], []).append(row["case_id"])
    scenarios = sorted(by_scenario)
    random.Random(SCENARIO_ORDER_SEED).shuffle(scenarios)
    orders = {}
    for reviewer, seed in INTERNAL_ORDER_SEEDS.items():
        order = []
        for scenario_id in scenarios:
            case_ids = sorted(by_scenario[scenario_id])
            local_seed = seed ^ int(hashlib.sha256(scenario_id.encode()).hexdigest()[:8], 16)
            random.Random(local_seed).shuffle(case_ids)
            order.extend(case_ids)
        orders[reviewer] = order
    return orders


def add_neutral_display_ids(public: list[dict], private: list[dict], order: list[str]) -> None:
    """Attach display-only Scenario NN / Proposal X labels without leaking provenance."""
    private_by_case = {row["case_id"]: row for row in private}
    public_by_case = {row["case_id"]: row for row in public}
    scenario_numbers: dict[str, int] = {}
    proposal_letters: dict[str, int] = {}
    for case_id in order:
        scenario_id = private_by_case[case_id]["scenario_id"]
        scenario_numbers.setdefault(scenario_id, len(scenario_numbers) + 1)
        proposal_index = proposal_letters.get(scenario_id, 0)
        proposal_letters[scenario_id] = proposal_index + 1
        letter = chr(ord("X") + proposal_index)
        public_by_case[case_id]["display_id"] = (
            f"Scenario {scenario_numbers[scenario_id]:02d} — Proposal {letter}"
        )


def build(root: Path, *, split: str) -> tuple[list[dict], list[dict]]:
    public, private = [], []
    frozen_by_scenario = None
    if split == "test":
        frozen = load_and_verify(root)
        frozen_by_scenario = {row["scenario_id"]: row for row in frozen["runs"]}
    for row in sorted((x for x in final_manifest(root) if x["split"] == split),
                      key=lambda x: x["scenario_id"]):
        candidates = runs(root, scenario_id=row["scenario_id"], configuration="B")
        if frozen_by_scenario is not None:
            selected = frozen_by_scenario[row["scenario_id"]]
            run = next((r for r in candidates if r["run_id"] == selected["run_id"]
                        and r["_path"] == selected["artifact_path"]), None)
        else:
            run = next((r for r in candidates if r.get("status") in B_COMPLETED_STATUSES
                        and not completed_b_integrity_issues(r)
                        and r.get("_scenario_hash_matches")), None)
        if run is None:
            raise RuntimeError(f"no compatible B result: {row['scenario_id']}")
        scenario = load_scenario(scenario_path(root, row["scenario_id"]))
        variants = [("initial", run.get("initial_proposal")),
                    ("final", run.get("final_proposal"))]
        identical = canonical(variants[0][1]) == canonical(variants[1][1])
        if identical:
            variants = [("initial_and_final", variants[0][1])]
        for role, raw in variants:
            case_id = neutral_id(row["scenario_id"], role,
                                 protocol=f"{split}_blind_v1")
            validation, result = None, None
            if raw is not None:
                events, validation = simulate(scenario, Proposal.model_validate(raw))
                result = ([event.model_dump(mode="json") for event in events]
                          if events is not None else None)
            visible_proposal, redactions = blind_proposal(raw)
            visible_profile = scenario.profile.model_dump(mode="json")
            # profile_id embeds the original Scenario ID in this dataset and has
            # no substantive value for the human judgment.
            visible_profile["profile_id"] = "blind_profile"
            packet = {
                "case_id": case_id,
                "user_request": scenario.user_request,
                "profile": visible_profile,
                "now": scenario.now.isoformat(),
                "original_calendar": [event.model_dump(mode="json")
                                      for event in scenario.calendar.events],
                "proposal": visible_proposal,
                "technical_validation": validation,
                "result_calendar": result,
                "no_changes": bool(raw is not None and not raw.get("changes")),
            }
            public.append(packet)
            private.append({
                "case_id": case_id,
                "scenario_id": row["scenario_id"],
                "run_id": run["run_id"],
                "source_role": role,
                "initial_final_identical": identical,
                "source_terminal_status": run["status"],
                "source_critic_accepted": run.get("critic_accepted"),
                "source_path": run["_path"],
                "source_sha256": file_sha256(root / run["_path"]),
                "rationale_provenance_redactions": redactions,
            })
    public.sort(key=lambda x: x["case_id"])
    private.sort(key=lambda x: x["case_id"])
    add_neutral_display_ids(public, private, reviewer_orders(private)["reviewer_a"])
    for packet in public:
        assert_public_packet_blinded(packet)
    serialized_public = canonical(public)
    leaked_ids = sorted({row["scenario_id"] for row in private
                         if row["scenario_id"] in serialized_public})
    if leaked_ids:
        raise ValueError(f"original scenario identifiers leaked into public packets: {leaked_ids}")
    return public, private


def structural_summary(public: list[dict], private: list[dict]) -> dict:
    invalid = sum(packet["result_calendar"] is None for packet in public)
    no_change = sum(packet["no_changes"] and packet["result_calendar"] is not None
                    for packet in public)
    identical = sum(row["initial_final_identical"] for row in private
                    if row["source_role"] == "initial_and_final")
    terminal = Counter(row["source_terminal_status"] for row in private
                       if row["source_role"] in {"final", "initial_and_final"})
    return {
        "unique_proposals": len(public),
        "scenarios": len({row["scenario_id"] for row in private}),
        "identical_initial_final_pairs_shown_once": identical,
        "quality_only_structural": invalid + no_change,
        "technically_invalid": invalid,
        "no_change_candidates": no_change,
        "potentially_autonomy_eligible_before_human_acceptability": len(public)-invalid-no_change,
        "terminal_status_counts_private_structural": dict(sorted(terminal.items())),
    }


def validate_in_memory(root: Path, *, split: str) -> dict:
    public, private = build(root, split=split)
    if len({x["case_id"] for x in public}) != len(public):
        raise ValueError("duplicate neutral case ids")
    if {x["case_id"] for x in public} != {x["case_id"] for x in private}:
        raise ValueError("public/private packet identities differ")
    for packet in public:
        assert_public_packet_blinded(packet)
    orders = reviewer_orders(private)
    if any(set(order) != {x["case_id"] for x in public} for order in orders.values()):
        raise ValueError("reviewer order does not cover each public case exactly once")
    private_by_case = {x["case_id"]: x for x in private}
    display_ids = [packet.get("display_id") for packet in public]
    if len(display_ids) != len(set(display_ids)) or any(not value for value in display_ids):
        raise ValueError("neutral display identifiers are missing or duplicated")
    return structural_summary(public, private) | {
        "scenario_order_seed": SCENARIO_ORDER_SEED,
        "internal_order_seeds": INTERNAL_ORDER_SEEDS,
        "rationale_provenance_redactions": sum(x["rationale_provenance_redactions"] for x in private),
    }


def persist(root: Path, public: list[dict], private: list[dict]) -> Path:
    out = root / "data/annotations/test_blind_v1"
    if out.exists():
        raise FileExistsError(f"annotation package already exists: {out}")
    out.mkdir(parents=True)
    atomic_write(out / "public_packets.json", public)
    atomic_write(out / "provenance_private.json", private)
    orders = reviewer_orders(private)
    rubric = root / "docs/FINAL_HUMAN_EVALUATION_RUBRIC.md"
    (out / "RUBRIC_SHA256.txt").write_text(file_sha256(rubric) + "\n", encoding="utf-8")
    for reviewer in ("reviewer_a",):
        forms = [blank_review(packet["case_id"], no_changes=packet["no_changes"],
                              technically_valid=packet["result_calendar"] is not None)
                 for packet in public]
        atomic_write(out / reviewer / "forms.json", forms)
        atomic_write(out / reviewer / "order.json", orders[reviewer])
    atomic_write(out / "package_manifest.json", {
        "protocol": "test_blind_v1",
        "approved_freeze_sha256": file_sha256(
            root / "eval/audits/final_gate_selection_2026-11-28/FINAL_EXPERIMENT_FREEZE_RECORD.json"),
        "public_packets_sha256": file_sha256(out / "public_packets.json"),
        "private_provenance_sha256": file_sha256(out / "provenance_private.json"),
        "frozen_b_manifest_sha256": file_sha256(root / MANIFEST_PATH),
        "rubric_sha256": file_sha256(rubric),
        "review_schema_sha256": file_sha256(root / "schemas/test_human_review_v1.schema.json"),
        "finalization_schema_sha256": file_sha256(root / "schemas/single_reviewer_finalization_v1.schema.json"),
        "reviewer_order_sha256": {reviewer:file_sha256(out/reviewer/"order.json")
                                  for reviewer in ("reviewer_a",)},
        "structural_summary": structural_summary(public, private),
        "presentation_order": {"scenario_seed": SCENARIO_ORDER_SEED,
          "internal_seeds": INTERNAL_ORDER_SEEDS,
          "single_reviewer": "reviewer_a",
          "within_scenario_order_randomized": True,
          "consecutive_same_scenario_proposals": True,
          "limitation": "consecutive presentation may introduce comparison or memory effects"},
        "rationale_blinding": {"scope": "display copy of rationale only; operations unchanged",
          "provenance_redactions": sum(x["rationale_provenance_redactions"] for x in private)},
        "hidden_from_reviewers": ["scenario identity", "initial/final role", "configuration",
          "Critic score/feedback/history", "fixed-rule outputs", "C1/C2 outputs/probabilities",
          "policy outputs", "reference proposals", "original scenario identifiers"],
    })
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--validate-dev", action="store_true",
                       help="validate blindness and contracts in memory on dev")
    modes.add_argument("--dry-run-test-structure", action="store_true",
                       help="print structural counts only; write no test packet")
    modes.add_argument("--confirm-after-freeze", action="store_true",
                       help="persist real test packets after human freeze approval")
    args = parser.parse_args()
    if args.validate_dev:
        print(json.dumps(validate_in_memory(ROOT, split="dev"), indent=2))
        return
    if args.dry_run_test_structure:
        print(json.dumps(validate_in_memory(ROOT, split="test"), indent=2))
        return
    public, private = build(ROOT, split="test")
    summary = structural_summary(public, private)
    freeze_path = ROOT / "eval/audits/final_gate_selection_2026-11-28/FINAL_EXPERIMENT_FREEZE_RECORD.json"
    if not freeze_path.exists():
        raise ValueError("approved final freeze record is required before real packet creation")
    freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
    if freeze.get("status") != "FINAL_FROZEN_HUMAN_APPROVED":
        raise ValueError("final freeze is not in approved status")
    frozen_b = load_and_verify(ROOT)
    freeze_b = freeze.get("frozen_test_b_runs", {})
    if (freeze_b.get("manifest_sha256") != file_sha256(ROOT / MANIFEST_PATH)
            or freeze_b.get("aggregate_sha256") != frozen_b["aggregate_sha256"]):
        raise ValueError("approved freeze does not match the frozen B inventory")
    output = persist(ROOT, public, private)
    print(json.dumps({"output": str(output.relative_to(ROOT)), **summary}, indent=2))


if __name__ == "__main__":
    main()
