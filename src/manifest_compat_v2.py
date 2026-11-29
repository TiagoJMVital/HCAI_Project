"""Explicit compatibility checks for certified manifest-only migrations."""
from __future__ import annotations

import json
from pathlib import Path

from final_dataset_v2 import manifest_sha256


def manifest_compatible(root: Path, recorded_hash: str | None, row: dict) -> bool:
    current = manifest_sha256(root)
    if recorded_hash == current:
        return True
    for path in (root / "data/manifest_migrations").glob("*.json"):
        migration = json.loads(path.read_text(encoding="utf-8"))
        if (migration.get("schema_version") == "manifest_migration_v1"
                and migration.get("old_manifest_sha256") == recorded_hash
                and migration.get("new_manifest_sha256") == current
                and row.get("split") in migration.get("unchanged_splits", [])
                and migration.get("unchanged_scenario_sha256", {}).get(row["scenario_id"])
                    == row.get("scenario_sha256")):
            return True
    return False
