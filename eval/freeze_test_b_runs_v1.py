"""Write or verify the deterministic inventory of the 30 selected test B runs."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from frozen_test_b_v1 import MANIFEST_PATH, inventory, load_and_verify
from test_annotation_v1 import atomic_write, file_sha256


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write-manifest", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    path = ROOT / MANIFEST_PATH
    if args.write_manifest:
        if path.exists():
            raise FileExistsError(f"refusing to overwrite frozen inventory: {path}")
        atomic_write(path, inventory(ROOT))
    frozen = load_and_verify(ROOT)
    print(json.dumps({
        "manifest": str(MANIFEST_PATH),
        "manifest_sha256": file_sha256(path),
        "run_count": frozen["run_count"],
        "aggregate_sha256": frozen["aggregate_sha256"],
        "terminal_status_counts": dict(sorted(Counter(
            row["terminal_status"] for row in frozen["runs"]).items())),
        "integrity_errors": [],
    }, indent=2))


if __name__ == "__main__":
    main()
