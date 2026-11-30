"""One-time content-preserving migration to train/development/evaluation."""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    status = list(csv.DictReader((ROOT / "docs/scenario_final_status.csv").open(encoding="utf-8")))
    moves = []
    for row in status:
        source = ROOT / row["scenario_path"]
        if row["split"] == "train":
            destination = ROOT / "scenarios/train" / row["family_id"] / source.name
        elif row["split"] == "test":
            destination = ROOT / "scenarios/evaluation" / row["family_id"] / source.name
        else:
            destination = ROOT / "scenarios/development" / row["family_id"] / source.name
        if not source.exists() and destination.exists():
            before = after = sha(destination)
        else:
            before = sha(source)
            destination.parent.mkdir(parents=True, exist_ok=True)
            source.rename(destination)
            after = sha(destination)
        if before != after or before != row["scenario_sha256"]:
            raise ValueError(f"hash mismatch while migrating {row['scenario_id']}")
        moves.append({"scenario_id": row["scenario_id"], "split": row["split"],
                      "original_path": row["scenario_path"],
                      "new_path": str(destination.relative_to(ROOT)),
                      "sha256_before": before, "sha256_after": after})
    sidecars = []
    for name in ("aggregate_requirements", "confirmed_changes"):
        source = ROOT / "scenarios" / name
        destination = ROOT / "data/scenario_sidecars" / name
        if source.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            source.rename(destination)
        for path in sorted(destination.glob("*.json")):
            sidecars.append({"path": str(path.relative_to(ROOT)), "sha256": sha(path)})
    payload = {"schema_version": "scenario_layout_migration_v1",
               "created_at": datetime.now(timezone.utc).isoformat(),
               "scientific_content_changed": False,
               "original_freeze_records_modified": False,
               "scenario_count": len(moves), "moves": moves, "sidecars": sidecars}
    target = ROOT / "data/manifest_migrations/scenario_layout_final_delivery_v1.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for directory in sorted((ROOT / "scenarios").glob("20/*")) + sorted((ROOT / "scenarios").glob("80/*")):
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
    for directory in (ROOT / "scenarios/20", ROOT / "scenarios/80"):
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
    print(json.dumps({"scenarios": len(moves), "sidecars": len(sidecars),
                      "manifest": str(target.relative_to(ROOT))}, indent=2))


if __name__ == "__main__":
    main()
