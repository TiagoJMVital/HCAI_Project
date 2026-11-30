"""Import only the Secundario development family from a reviewed ZIP.

The importer refuses any train/test manifest difference, replaces the ten dev
JSON files atomically enough for this repository workflow, and writes an
explicit manifest-migration certificate.  It never reads reference proposals
as model or agent input.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEV_FAMILY = "high_school_student_schedule_conflict"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    active_path = ROOT / "scenarios/benchmark_manifest.json"
    active_bytes = active_path.read_bytes()
    active = json.loads(active_bytes)
    with tempfile.TemporaryDirectory(prefix="hcai-dev-import-") as label:
        stage = Path(label)
        with zipfile.ZipFile(args.zip) as archive:
            archive.extractall(stage)
        incoming = json.loads((stage / "benchmark_manifest.json").read_text(encoding="utf-8"))
        old_rows = {row["scenario_id"]: row for row in active["scenarios"]}
        new_rows = {row["scenario_id"]: row for row in incoming["scenarios"]}
        old_nondev = {sid: row for sid, row in old_rows.items() if row["split"] != "dev"}
        new_nondev = {sid: row for sid, row in new_rows.items() if row["split"] != "dev"}
        if old_nondev != new_nondev:
            raise SystemExit("refusing import: ZIP changes train/test manifest rows")
        dev = [row for row in incoming["scenarios"]
               if row["split"] == "dev" and row["family_id"] == DEV_FAMILY]
        if len(dev) != 10:
            raise SystemExit("refusing import: expected exactly ten Secundario dev rows")
        staged_files = {json.loads(path.read_text(encoding="utf-8"))["scenario_id"]: path
                        for path in (stage / "Secundario").glob("*.json")}
        if set(staged_files) != {row["scenario_id"] for row in dev}:
            raise SystemExit("refusing import: staged JSON IDs differ from dev manifest")
        print("manifest non-dev rows unchanged: 90")
        print("development IDs:")
        for row in sorted(dev, key=lambda item: item["scenario_id"]):
            print(" ", row["scenario_id"])
        if not args.apply:
            print("dry-run only; pass --apply to import")
            return 0

        destination = ROOT / "scenarios/80/Secundario"
        old_dev_files = sorted(destination.glob("*.json"))
        for path in old_dev_files:
            path.unlink()
        for sid, source in staged_files.items():
            shutil.copyfile(source, destination / source.name)
        merged = dict(active)
        merged["scenarios"] = [row for row in active["scenarios"] if row["split"] != "dev"] + dev
        merged["scenarios"].sort(key=lambda row: row["scenario_id"])
        active_path.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

        status_path = ROOT / "docs/scenario_final_status.csv"
        with status_path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
            fields = list(rows[0])
        existing = {row["scenario_id"]: row for row in rows if row["split"] != "dev"}
        template = next(row for row in rows if row["split"] == "dev")
        for manifest_row in dev:
            sid = manifest_row["scenario_id"]
            source = staged_files[sid]
            row = dict(template)
            row.update(scenario_id=sid, family_id=DEV_FAMILY, split="dev",
                       scenario_path=f"scenarios/80/Secundario/{source.name}",
                       scenario_sha256=sha256(destination / source.name),
                       state="ready_for_pilot", reason="refined development scenario")
            existing[sid] = row
        with status_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(sorted(existing.values(), key=lambda row: row["scenario_id"]))

        migration = {
            "schema_version": "manifest_migration_v1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "reason": "replace only the Secundario development family",
            "old_manifest_sha256": hashlib.sha256(active_bytes).hexdigest(),
            "new_manifest_sha256": sha256(active_path),
            "unchanged_splits": ["train", "test"],
            "unchanged_scenario_sha256": {
                row["scenario_id"]: sha256(ROOT / next(item["scenario_path"] for item in rows
                    if item["scenario_id"] == row["scenario_id"]))
                for row in active["scenarios"] if row["split"] != "dev"
            },
            "removed_dev_ids": sorted(set(old_rows) - set(new_rows)),
            "added_dev_ids": sorted(set(new_rows) - set(old_rows)),
        }
        migration_dir = ROOT / "data/manifest_migrations"
        migration_dir.mkdir(parents=True, exist_ok=True)
        (migration_dir / "secundario_refinement_2026-11-27.json").write_text(
            json.dumps(migration, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("imported ten development scenarios")
        print("manifest:", active_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
