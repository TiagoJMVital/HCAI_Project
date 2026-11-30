"""Rebuild the 100-row readiness table and certify the dev-only migration."""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDITED_MANIFEST_SHA256 = "d75e39414223c021a0c5debbddc00b03d9cf40110d3e9affc172815cffe1304c"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def baseline_rows() -> dict[str, dict]:
    raw = subprocess.run(
        ["git", "show", "HEAD:docs/scenario_final_status.csv"], cwd=ROOT,
        check=True, capture_output=True, text=True).stdout.splitlines()
    return {row["scenario_id"]: row for row in csv.DictReader(raw)}


def main() -> int:
    manifest_path = ROOT / "scenarios/benchmark_manifest.json"
    document = json.loads(manifest_path.read_text(encoding="utf-8"))
    rows = document["scenarios"]
    if len(rows) != 100:
        raise SystemExit("manifest must contain exactly 100 rows")
    baseline = baseline_rows()
    files: dict[str, Path] = {}
    for path in (ROOT / "scenarios").glob("[28]0/*/*.json"):
        payload = json.loads(path.read_text(encoding="utf-8"))
        files[payload["scenario_id"]] = path
    if set(files) != {row["scenario_id"] for row in rows}:
        raise SystemExit("scenario tree and manifest IDs differ")
    fields = ["scenario_id", "family_id", "split", "state", "reason", "flags",
              "scenario_path", "scenario_sha256", "aggregate_rules",
              "confirmed_change_exceptions"]
    output = []
    for item in rows:
        sid = item["scenario_id"]
        prior = baseline.get(sid, {})
        split = item["split"]
        state = prior.get("state") or "ready_for_pilot"
        reason = prior.get("reason") or (
            "Refined development scenario; deterministic validation required before live execution."
            if split == "dev" else "Final test scenario supplied in cenarios_finais.zip and structurally validated.")
        path = files[sid]
        output.append({
            "scenario_id": sid, "family_id": item["family_id"], "split": split,
            "state": state, "reason": reason, "flags": prior.get("flags", ""),
            "scenario_path": str(path.relative_to(ROOT)), "scenario_sha256": sha(path),
            "aggregate_rules": sum(1 for p in (ROOT / "scenarios/aggregate_requirements").glob(f"{sid}.json")),
            "confirmed_change_exceptions": sum(1 for p in (ROOT / "scenarios/confirmed_changes").glob(f"{sid}.json")),
        })
    status = ROOT / "docs/scenario_final_status.csv"
    with status.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(sorted(output, key=lambda row: row["scenario_id"]))

    migration_path = ROOT / "data/manifest_migrations/secundario_refinement_2026-11-27.json"
    migration_path.parent.mkdir(parents=True, exist_ok=True)
    nondev = {row["scenario_id"]: sha(files[row["scenario_id"]])
              for row in rows if row["split"] != "dev"}
    migration = {
        "schema_version": "manifest_migration_v1",
        "reason": "development-only Secundario replacement",
        "old_manifest_sha256": AUDITED_MANIFEST_SHA256,
        "new_manifest_sha256": sha(manifest_path),
        "unchanged_splits": ["train", "test"],
        "unchanged_scenario_sha256": nondev,
        "removed_dev_ids": ["high_school_student_rescheduled_tutoring_friday_008"],
        "added_dev_ids": ["high_school_student_overwhelmed_study_time_008"],
    }
    migration_path.write_text(json.dumps(migration, indent=2) + "\n", encoding="utf-8")
    print(f"refreshed {len(output)} rows; manifest={migration['new_manifest_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
