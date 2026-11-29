"""Print verified frozen B artifact paths, one per line, for offline shell loops."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from frozen_test_b_v1 import load_and_verify

for row in load_and_verify(ROOT)["runs"]:
    print(row["artifact_path"])
