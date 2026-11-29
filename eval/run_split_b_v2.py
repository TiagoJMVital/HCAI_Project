"""Sequential, resumable configuration-B runner for official test or dev rows.

Status and dry-run modes never call a provider.  Live mode is intentionally
manual and stops the whole batch on the first HTTP/stream 429, 401 or 403.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "eval")]

from benchmark_v2 import atomic_json  # noqa: E402
from calendar_v2 import SIMULATOR_VERSION  # noqa: E402
from checkpoint_v2 import load_checkpoint  # noqa: E402
from critic import RESULT_CALENDAR_VERSION, SYSTEM as CRITIC_SYSTEM  # noqa: E402
from final_dataset_v2 import FAMILY_FOLDERS, final_manifest, manifest_sha256  # noqa: E402
from llm import get_provider  # noqa: E402
from manifest_compat_v2 import manifest_compatible  # noqa: E402
from pipeline_b import CriticSettings  # noqa: E402
from proposer_v2 import (PROPOSER_WIRE_SCHEMA_SHA256, PROPOSER_WIRE_SCHEMA_VERSION,
                         REVISION_GUIDANCE, SYSTEM_V2)  # noqa: E402
from run_catalog_v2 import runs  # noqa: E402
from run_completion_v2 import (B_COMPLETED_STATUSES, TechnicalRunError,
                               archive_technical_failure, completed_b_integrity_issues)  # noqa: E402
from run_config_b_v2 import run_one  # noqa: E402


def prompt_versions() -> dict:
    return {"proposer_sha256": hashlib.sha256(SYSTEM_V2.encode()).hexdigest(),
            "proposer_wire_schema_version": PROPOSER_WIRE_SCHEMA_VERSION,
            "proposer_wire_schema_sha256": PROPOSER_WIRE_SCHEMA_SHA256,
            "proposer_revision_sha256": hashlib.sha256(REVISION_GUIDANCE.encode()).hexdigest(),
            "critic_sha256": hashlib.sha256(CRITIC_SYSTEM.encode()).hexdigest()}


def select(rows: list[dict], split: str, *, family: str | None, only: str | None) -> list[dict]:
    selected = [row for row in rows if row["split"] == split]
    expected = 30 if split == "test" else 10
    if len(selected) != expected:
        raise ValueError(f"official {split} split must contain exactly {expected} scenarios")
    if only:
        match = next((row for row in selected if row["scenario_id"] == only), None)
        if match is None:
            raise ValueError(f"--only is not an official {split} scenario")
        selected = [match]
    if family:
        aliases = {value.lower(): key for key, value in FAMILY_FOLDERS.items()}
        family_id = aliases.get(family.lower(), family)
        selected = [row for row in selected if row["family_id"] == family_id]
        if not selected:
            raise ValueError(f"--family selects no {split} scenarios")
    return sorted(selected, key=lambda row: (row["family_id"], row["scenario_id"]))


def compatible_run(root: Path, row: dict, proposer, critic) -> dict | None:
    expected = {
        "schema_version": "2.0", "configuration": "B",
        "scenario_sha256": row["scenario_sha256"],
        "simulator_version": SIMULATOR_VERSION,
        "result_calendar_version": RESULT_CALENDAR_VERSION,
        "prompt_versions": prompt_versions(),
        "proposer_provider": proposer.name, "proposer_model": proposer.model,
        "critic_provider": critic.name, "critic_model": critic.model,
        "proposer_generation_config": proposer.generation_config(),
        "critic_generation_config": critic.generation_config(),
        "critic_settings": CriticSettings().__dict__,
    }
    for record in runs(root, scenario_id=row["scenario_id"], configuration="B"):
        if (record.get("status") in B_COMPLETED_STATUSES
                and not completed_b_integrity_issues(record)
                and all(record.get(key) == value for key, value in expected.items())
                and manifest_compatible(root, record.get("dataset_manifest_sha256"), row)):
            return record
    return None


def recoverable_checkpoint(root: Path, row: dict, proposer, critic) -> Path | None:
    base = root / "eval/checkpoints" / row["scenario_id"]
    candidates = sorted(base.glob("*/B/checkpoint.json"),
                        key=lambda path: path.stat().st_mtime_ns, reverse=True)
    for path in candidates:
        try:
            record = load_checkpoint(path)
        except (ValueError, OSError, json.JSONDecodeError):
            continue
        context = record["checkpoint"]["scientific_context"]
        if (context.get("scenario_sha256") == row["scenario_sha256"]
                and manifest_compatible(root, context.get("dataset_manifest_sha256"), row)
                and context.get("prompt_versions") == prompt_versions()
                and context.get("proposer_provider") == proposer.name
                and context.get("proposer_model") == proposer.model
                and context.get("critic_provider") == critic.name
                and context.get("critic_model") == critic.model
                and context.get("critic_settings") == CriticSettings().__dict__):
            # A checkpoint from the pre-migration manifest cannot be passed to
            # run_one's exact context check. Completed stages remain preserved,
            # but an explicit migrated checkpoint is required for actual resume.
            if context.get("dataset_manifest_sha256") == manifest_sha256(root):
                return path
    return None


def technical_failures(root: Path, scenario_id: str) -> list[Path]:
    return sorted((root / "eval/technical_failures" / scenario_id).glob("*/B/*.json"))


def error_code(record: dict) -> int | None:
    diagnostics = record.get("rate_limit_diagnostics") or record.get("llm_diagnostics") or {}
    statuses = [diagnostics.get("http_status")]
    statuses += [item.get("http_status") for item in diagnostics.get("attempts", [])
                 if isinstance(item, dict)]
    text = (str(record.get("error", "")) + json.dumps(diagnostics, ensure_ascii=False)).lower()
    for code in (429, 401, 403):
        if code in statuses or str(code) in text:
            return code
    return 429 if record.get("rate_limit_diagnostics") else None


def snapshot(args, rows, proposer, critic) -> tuple[list[dict], dict]:
    states = []
    for row in rows:
        complete = compatible_run(ROOT, row, proposer, critic)
        checkpoint = None if complete else recoverable_checkpoint(ROOT, row, proposer, critic)
        failures = technical_failures(ROOT, row["scenario_id"])
        state = "completed" if complete else "checkpoint" if checkpoint else "technical_failure" if failures else "pending"
        states.append({"row": row, "state": state, "run": complete,
                       "checkpoint": checkpoint, "technical_failures": failures})
    count = Counter(item["state"] for item in states)
    by_family = {}
    for family in sorted({item["row"]["family_id"] for item in states}):
        subset = [item for item in states if item["row"]["family_id"] == family]
        by_family[family] = dict(Counter(item["state"] for item in subset)) | {"total": len(subset)}
    unfavorable = sum(item["state"] == "completed" and item["run"].get("status") != "proposal_ready"
                      for item in states)
    summary = {"split": args.split, "total": len(states), "completed": count["completed"],
               "pending": len(states) - count["completed"], "never_started_pending": count["pending"],
               "scientific_terminal_unfavorable": unfavorable,
               "recoverable_checkpoints": count["checkpoint"],
               "technical_failures": count["technical_failure"], "by_family": by_family,
               "next_scenario": next((item["row"]["scenario_id"] for item in states
                                      if item["state"] != "completed"), None)}
    return states, summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("test", "dev"), default="test")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--require-complete", action="store_true",
                        help="status-only check that exits nonzero unless every selected scenario is terminal")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--family")
    parser.add_argument("--only")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--experiment-id")
    parser.add_argument("--repeat-index", type=int, default=0)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be >= 1")
    if args.repeat_index < 0:
        parser.error("--repeat-index must be >= 0")
    os.environ["IAEDU_RATE_LIMIT_MAX_RETRIES"] = "0"
    rows = select(final_manifest(ROOT, validate_scenarios=True), args.split,
                  family=args.family, only=args.only)
    proposer = get_provider(role="PROPOSER", provider="iaedu")
    critic = get_provider(role="CRITIC", provider="iaedu")
    if (proposer.generation_config().get("rate_limit_max_retries") != 0
            or critic.generation_config().get("rate_limit_max_retries") != 0):
        raise SystemExit("PRECHECK FAILED: IAedu rate-limit retries are not zero")
    states, summary = snapshot(args, rows, proposer, critic)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if args.status or args.require_complete:
        return 0 if not args.require_complete or summary["completed"] == summary["total"] else 1
    pending = [item for item in states if item["state"] != "completed"]
    if args.limit is not None:
        pending = pending[:args.limit]
    for item in pending:
        label = "RESUME" if item["checkpoint"] else "RUN"
        print(f"{'WOULD ' if args.dry_run else ''}{label} {item['row']['scenario_id']}")
    if args.dry_run:
        return 0
    experiment_id = args.experiment_id or f"{args.split}_b_{datetime.now(timezone.utc):%Y%m%d}"
    for index, item in enumerate(pending, 1):
        row = item["row"]
        checkpoint = item["checkpoint"] if args.resume or item["checkpoint"] else None
        print(f"RUNNING {index}/{len(pending)} {row['scenario_id']}", flush=True)
        try:
            path = run_one(ROOT, row["scenario_id"], proposer, critic, CriticSettings(),
                           experiment_id=experiment_id, repeat_index=args.repeat_index,
                           resume_checkpoint=checkpoint, manifest_row=row,
                           scenario_path=Path(row["scenario_path"]),
                           dataset_manifest_sha256=manifest_sha256(ROOT))
        except TechnicalRunError as exc:
            failure = archive_technical_failure(ROOT, exc.record)
            code = error_code(exc.record)
            cp = (ROOT / "eval/checkpoints" / row["scenario_id"] /
                  str(exc.record.get("run_id")) / "B/checkpoint.json")
            print(f"TECHNICAL FAILURE code={code or 'n/a'} scenario={row['scenario_id']} "
                  f"agent={exc.record.get('error_stage')} iteration={exc.record.get('refinements')} "
                  f"checkpoint={cp if cp.exists() else 'none'} artifact={failure}", file=sys.stderr)
            if code in {429, 401, 403}:
                resume = (f"python eval/run_split_b_v2.py --split {args.split} --resume "
                          f"--experiment-id {experiment_id} --repeat-index {args.repeat_index}")
                print(f"STOPPED IMMEDIATELY; resume command: {resume}", file=sys.stderr)
                return 2
            continue
        print(f"COMPLETED {row['scenario_id']} {path}", flush=True)
    final_states, final_summary = snapshot(args, rows, proposer, critic)
    del final_states
    target = ROOT / "eval" / f"{args.split}_b_last_summary.json"
    atomic_json(target, final_summary | {"experiment_id": experiment_id})
    return 0 if final_summary["completed"] == final_summary["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
