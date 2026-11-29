"""Create the exact, reviewed pathspec for the frozen-components commit."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "eval/audits/final_gate_selection_2026-11-28"
RECORD = BASE / "FINAL_EXPERIMENT_FREEZE_RECORD_PROPOSED.json"
TARGET = BASE / "frozen_component_paths.txt"
FORBIDDEN = (".env", ".venv/", "__pycache__/", ".pytest_cache/", "keys.txt")
SENSITIVE_TOKENS = ("credential", "secret", "api_key", "apikey")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify-staged", action="store_true")
    args=parser.parse_args()
    if args.verify_staged:
        allowed=set(TARGET.read_text(encoding="utf-8").splitlines())
        staged=set(subprocess.check_output(["git","diff","--cached","--name-only"],cwd=ROOT,text=True).splitlines())
        unexpected=sorted(staged-allowed)
        sensitive=sorted(path for path in staged if path==".env" or path.startswith(FORBIDDEN)
                         or any(token in path.lower() for token in SENSITIVE_TOKENS))
        if unexpected or sensitive:raise ValueError({"unexpected_staged":unexpected,"sensitive_staged":sensitive})
        print(json.dumps({"staged_files":len(staged),"unexpected_staged":[],"sensitive_staged":[]},indent=2))
        return
    record = json.loads(RECORD.read_text(encoding="utf-8"))
    paths = set(record["component_sha256"])
    paths.update(row["scenario_path"].replace(str(ROOT) + "/", "")
                 for row in record["test_scenario_sha256_entries"])
    frozen = json.loads((ROOT / record["frozen_test_b_runs"]["manifest"]).read_text())
    paths.update(row["artifact_path"] for row in frozen["runs"])
    # final_manifest validates the whole 100-scenario dataset. Include every
    # active scenario and every formerly tracked scenario path so deletions are
    # staged explicitly when the manifest replaced a file.
    paths.update(str(path.relative_to(ROOT)) for path in (ROOT / "scenarios").rglob("*.json"))
    tracked_scenarios = subprocess.check_output(
        ["git", "ls-files", "scenarios"], cwd=ROOT, text=True).splitlines()
    paths.update(tracked_scenarios)
    paths.add(str(TARGET.relative_to(ROOT)))
    bad = [path for path in paths if path == ".env" or path.startswith(FORBIDDEN)
           or any(token in path.lower() for token in SENSITIVE_TOKENS)]
    tracked = set(subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines())
    missing = [path for path in paths if not (ROOT / path).is_file()
               and path != str(TARGET.relative_to(ROOT)) and path not in tracked]
    if bad or missing:
        raise ValueError({"forbidden": sorted(bad), "missing": sorted(missing)})
    TARGET.write_text("\n".join(sorted(paths)) + "\n", encoding="utf-8")
    print(json.dumps({"pathspec": str(TARGET.relative_to(ROOT)), "files": len(paths),
                      "forbidden_entries": []}, indent=2))


if __name__ == "__main__":
    main()
