"""Atomic, credential-free checkpoints for resumable configuration-B runs."""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

from benchmark_v2 import atomic_json

CHECKPOINT_SCHEMA_VERSION = "b_checkpoint_v1"


def canonical_sha256(payload: object) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def checkpoint_path(root: Path, scenario_id: str, run_id: str) -> Path:
    for value, label in ((scenario_id, "scenario ID"), (run_id, "run ID")):
        if not value or Path(value).name != value or value in {".", ".."}:
            raise ValueError(f"unsafe checkpoint {label}")
    return root / "eval" / "checkpoints" / scenario_id / run_id / "B" / "checkpoint.json"


def write_checkpoint(path: Path, record: dict, *, stage: str, iteration: int,
                     scientific_context: dict, elapsed_seconds: float) -> None:
    payload = deepcopy(record)
    payload["checkpoint"] = {
        "schema_version": CHECKPOINT_SCHEMA_VERSION,
        "stage": stage,
        "iteration": iteration,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "elapsed_seconds": round(elapsed_seconds, 3),
        "scientific_context_sha256": canonical_sha256(scientific_context),
        "scientific_context": scientific_context,
        "credentials_persisted": False,
    }
    atomic_json(path, payload)


def load_checkpoint(path: Path, *, expected_context: dict | None = None) -> dict:
    record = json.loads(path.read_text(encoding="utf-8"))
    metadata = record.get("checkpoint")
    if not isinstance(metadata, dict) or metadata.get("schema_version") != CHECKPOINT_SCHEMA_VERSION:
        raise ValueError("unsupported or missing checkpoint metadata")
    context = metadata.get("scientific_context")
    if not isinstance(context, dict) or metadata.get("scientific_context_sha256") != canonical_sha256(context):
        raise ValueError("checkpoint scientific context hash is invalid")
    if expected_context is not None and context != expected_context:
        raise ValueError("checkpoint scientific context is incompatible")
    if record.get("status") not in {"running", "proposer_error", "critic_error"}:
        raise ValueError("only an unfinished or retryable technical checkpoint can be resumed")
    if metadata.get("credentials_persisted") is not False:
        raise ValueError("checkpoint credential-safety marker is invalid")
    return record
