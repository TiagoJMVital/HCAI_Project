"""Batch-derive A-paired from the 30 frozen B sources without overwriting."""
from __future__ import annotations
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path[:0]=[str(ROOT/"src"),str(ROOT/"eval")]
from derive_a_paired_v2 import derive
from final_dataset_v2 import combined_manifest
from frozen_test_b_v1 import frozen_source_paths
from run_paths_v2 import run_result_path

def main():
 p=argparse.ArgumentParser(description=__doc__);m=p.add_mutually_exclusive_group(required=True);m.add_argument("--dry-run",action="store_true");m.add_argument("--confirm-frozen",action="store_true");a=p.parse_args()
 sources=frozen_source_paths(ROOT)
 if a.dry_run:
  print(json.dumps({"frozen_b_sources":len(sources),"existing_a_paired":sum(any((path.parent.parent/"A_paired").glob("*.json")) for path in sources),"llm_calls":0},indent=2));return
 manifest={row["scenario_id"]:row for row in combined_manifest(ROOT)};summary={"created":0,"verified_existing":0}
 for source in sources:
  b=json.loads(source.read_text());out=run_result_path(ROOT,b["scenario_id"],b["run_id"],"A_paired",manifest_row=manifest[b["scenario_id"]])
  if out.exists():
   existing=json.loads(out.read_text());want=hashlib.sha256(source.read_bytes()).hexdigest()
   if existing.get("source_b_sha256")!=want or existing.get("configuration")!="A_paired":raise ValueError(f"stale A-paired: {out}")
   summary["verified_existing"]+=1
  else:derive(source);summary["created"]+=1
 print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
