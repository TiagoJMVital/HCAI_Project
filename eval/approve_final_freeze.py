"""Verify and seal the proposed freeze after explicit human approval."""
from __future__ import annotations
import argparse,hashlib,json,subprocess
from datetime import date
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
BASE=ROOT/"eval/audits/final_gate_selection_2026-11-28"
import sys
sys.path.insert(0,str(ROOT/"src"))
from frozen_test_b_v1 import load_and_verify

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def committed_sha(commit,relative):
    raw=subprocess.check_output(["git","show",f"{commit}:{relative}"],cwd=ROOT)
    return hashlib.sha256(raw).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--confirm-final-freeze",action="store_true");a=p.parse_args()
    if not a.confirm_final_freeze:p.error("explicit --confirm-final-freeze is required")
    source=BASE/"FINAL_EXPERIMENT_FREEZE_RECORD_PROPOSED.json";record=json.loads(source.read_text())
    if record["status"]!="PROPOSED_FINAL_FREEZE_REQUIRES_HUMAN_APPROVAL":raise ValueError("unexpected proposed status")
    commit=record.get("components_commit")
    if not commit or record.get("commit_binding_status")!="bound_to_components_commit":
        raise ValueError("freeze record is not bound to the frozen-components commit")
    subprocess.check_call(["git","cat-file","-e",f"{commit}^{{commit}}"],cwd=ROOT)
    mismatches=[]
    frozen_b=load_and_verify(ROOT)
    if (record.get("frozen_test_b_runs",{}).get("aggregate_sha256")
            != frozen_b["aggregate_sha256"]):mismatches.append("frozen_test_b_runs:aggregate")
    for row in frozen_b["runs"]:
        try: committed=committed_sha(commit,row["artifact_path"])
        except subprocess.CalledProcessError: committed=None
        if committed!=row["artifact_sha256"]:mismatches.append(f"frozen_b_commit:{row['scenario_id']}")
    for relative,expected in record["component_sha256"].items():
        path=ROOT/relative
        if (not path.exists() or sha(path)!=expected
                or committed_sha(commit,relative)!=expected):mismatches.append(relative)
    for scenario_id,expected in record["test_scenario_sha256"].items():
        matches=list((ROOT/"scenarios").rglob(f"{scenario_id.rsplit('_',1)[0]}.json"))
        if len(matches)!=1 or sha(matches[0])!=expected:mismatches.append(f"scenario:{scenario_id}")
        elif committed_sha(commit,str(matches[0].relative_to(ROOT)))!=expected:mismatches.append(f"scenario_commit:{scenario_id}")
    for row in record.get("dataset_scenario_sha256_entries",[]):
        path=ROOT/row["scenario_path"]
        if not path.is_file() or sha(path)!=row["sha256"]:
            mismatches.append(f"dataset_scenario:{row['scenario_id']}")
        elif committed_sha(commit,row["scenario_path"])!=row["sha256"]:
            mismatches.append(f"dataset_scenario_commit:{row['scenario_id']}")
    if mismatches:raise ValueError(f"freeze verification failed: {mismatches}")
    target=BASE/"FINAL_EXPERIMENT_FREEZE_RECORD.json"
    if target.exists():raise FileExistsError(target)
    record["status"]="FINAL_FROZEN_HUMAN_APPROVED"
    record["approved_at"]=str(date.today())
    record["proposed_record_sha256"]=sha(source)
    record["approval_record_commit_semantics"]="this sealed file is committed in a second commit; the final tag points to that second commit"
    record["change_lock"]="no post-approval scientific changes based on test results"
    target.write_text(json.dumps(record,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(target)
if __name__=="__main__":main()
