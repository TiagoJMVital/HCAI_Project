"""Read-only presentation model for frozen and post-evaluation runs.

This module only interprets persisted artefacts.  It never calls a provider,
changes a scientific decision, or writes to the frozen evaluation tree.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from final_dataset_v2 import final_manifest, scenario_path
from run_completion_v2 import validate_completed_b_integrity

FAMILY_NAMES = {
    "cleaning_lady_schedule_conflict": "Cleaning professional",
    "international_project_manager_schedule_conflict": "International project manager",
    "university_professor_schedule_conflict": "University professor",
}
CONFIG_DIRS = {"a_paired": "A_paired", "b": "B", "c1": "C", "c2": "C2"}


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def official_runs(root: Path) -> list[dict]:
    """Return the one frozen B run per official test scenario."""
    frozen = _read(root / "eval/audits/final_gate_selection_2026-11-28/frozen_test_b_runs_v1.json")
    rows = []
    for item in frozen["runs"]:
        b_path = root / item["artifact_path"]
        b = _read(b_path)
        rows.append({"scenario_id": b["scenario_id"], "family_id": b["family"],
                     "run_id": b["run_id"], "generated_at": b.get("generated_at"),
                     "b_path": b_path, "official": True})
    return sorted(rows, key=lambda row: (row["family_id"], row["scenario_id"]))


def demo_runs(root: Path) -> list[dict]:
    rows = []
    for path in sorted((root / "eval/runs/demo").glob("*/*/B/*.json")):
        try:
            b = _read(path)
            validate_completed_b_integrity(b)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        rows.append({"scenario_id": b["scenario_id"], "family_id": b["family"],
                     "run_id": b["run_id"], "generated_at": b.get("generated_at"),
                     "b_path": path, "official": False})
    return sorted(rows, key=lambda row: row.get("generated_at") or "", reverse=True)


def load_bundle(root: Path, row: dict) -> dict:
    b_path = Path(row["b_path"])
    base = b_path.parent.parent
    bundle = {"b": _read(b_path), "official": row["official"]}
    for key, folder in CONFIG_DIRS.items():
        if key == "b":
            continue
        path = base / folder / f"{row['scenario_id']}.json"
        bundle[key] = _read(path) if path.is_file() else None
    bundle["scenario"] = _read(scenario_path(root, row["scenario_id"]))
    return bundle


def operation_signature(proposal: dict | None) -> list[tuple]:
    return [tuple(sorted(change.items(), key=lambda item: item[0]))
            for change in (proposal or {}).get("changes", [])]


def iteration_summary(iteration: dict, previous: dict | None = None) -> dict:
    proposal = iteration.get("proposal") or {}
    validation = iteration.get("validation") or {}
    critic = iteration.get("critic_evaluation") or {}
    policy = iteration.get("acceptance_policy") or {}
    changes = proposal.get("changes") or []
    counts = Counter(change.get("type", "unknown") for change in changes)
    operational_changed = (previous is not None and
                           operation_signature(proposal) != operation_signature(previous.get("proposal")))
    rationale_changed = (previous is not None and
                         proposal.get("rationale") != (previous.get("proposal") or {}).get("rationale"))
    return {
        "operation_text": ", ".join(f"{count} {kind}" for kind, count in sorted(counts.items()))
                          or "No operations proposed",
        "valid": validation.get("valid"), "violations": validation.get("violations") or [],
        "warnings": validation.get("warnings") or [], "critic_feedback": critic.get("feedback"),
        "critic_weaknesses": critic.get("weaknesses") or [], "score": critic.get("overall"),
        "accepted": policy.get("accepted"), "revision_causes": policy.get("revision_causes") or [],
        "operational_changed": operational_changed, "rationale_changed": rationale_changed,
        "rationale_only": bool(previous is not None and not operational_changed and rationale_changed),
    }


def pipeline_outcome(b: dict) -> dict:
    status = b.get("status")
    proposal = b.get("final_proposal") or {}
    validation = b.get("technical_validation") or {}
    reached_gate = (status == "proposal_ready" and b.get("critic_accepted") is True
                    and validation.get("valid") and bool(proposal.get("changes")))
    if status == "deferred_invalid_proposal":
        terminal = "Validator rejection"
        reason = "The revision limit was reached with a technically invalid proposal."
    elif status == "deferred_critic_threshold":
        terminal = "Critic rejection"
        reason = "The revision limit was reached without Critic acceptance."
    elif not proposal.get("changes"):
        terminal = "No changes proposed"
        reason = "The accepted proposal contains no calendar operations; this is not automatically success."
    else:
        terminal = "Accepted proposal"
        reason = "The proposal passed deterministic validation and the Critic acceptance policy."
    return {"produced": b.get("final_proposal") is not None, "validator_passed": validation.get("valid"),
            "critic_accepted": b.get("critic_accepted"), "revision_limit_reached":
            b.get("refinements") == (b.get("critic_settings") or {}).get("max_refinements"),
            "reached_gate": reached_gate, "terminal": terminal, "reason": reason}


def annotations(root: Path, scenario_id: str) -> dict | None:
    primary_rows = _read(root / "docs/final_report/data/original_blind/refinement_rows.json")
    revised_rows = _read(root / "eval/audits/final_evaluation/refinement_rows.json")
    primary = next((row for row in primary_rows if row["scenario_id"] == scenario_id), None)
    revised = next((row for row in revised_rows if row["scenario_id"] == scenario_id), None)
    return {"primary": primary, "revised": revised} if primary else None


def global_summary(root: Path) -> dict:
    rows = _read(root / "docs/final_report/data/original_blind/end_to_end_rows.json")
    metrics = _read(root / "docs/final_report/data/original_blind/gate_metrics.json")
    refinement = _read(root / "docs/final_report/data/original_blind/refinement_rows.json")
    return {"n": len(rows), "terminal": dict(Counter(row["terminal_status"] for row in rows)),
            "initial_acceptable": sum((r.get("initial_human") or {}).get("scheduling_acceptability") == "yes" for r in refinement),
            "final_acceptable": sum((r.get("final_human") or {}).get("scheduling_acceptability") == "yes" for r in refinement),
            "revisions": dict(Counter(r["refinements"] for r in refinement)), "gate_metrics": metrics}


def available_scenarios(root: Path) -> list[dict]:
    return sorted(final_manifest(root), key=lambda row: (row["split"], row["family_id"], row["scenario_id"]))
