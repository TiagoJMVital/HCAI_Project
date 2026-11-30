"""Import completed B proposals for human review; no Gate inference."""
from __future__ import annotations
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path[:0]=[str(ROOT/'src'),str(ROOT/'eval')]
from final_dataset_v2 import final_manifest
from proposal_catalog_v2 import import_result
from run_catalog_v2 import runs
from run_completion_v2 import B_COMPLETED_STATUSES,completed_b_integrity_issues

def main():
 p=argparse.ArgumentParser(description=__doc__); p.add_argument('--split',choices=('train','dev','test'),required=True); p.add_argument('--only'); a=p.parse_args()
 rows={r['scenario_id']:r for r in final_manifest(ROOT) if r['split']==a.split}
 if a.only:
  if a.only not in rows: p.error('--only is outside selected split')
  rows={a.only:rows[a.only]}
 imported=[]; skipped=[]
 for sid in sorted(rows):
  record=next((r for r in runs(ROOT,scenario_id=sid,configuration='B')
               if r.get('status') in B_COMPLETED_STATUSES and not completed_b_integrity_issues(r)
               and r.get('_scenario_hash_matches')),None)
  if record is None: skipped.append({'scenario_id':sid,'reason':'no compatible terminal B'}); continue
  try: path=import_result(ROOT,ROOT/record['_path'])
  except FileExistsError: skipped.append({'scenario_id':sid,'reason':'already imported'})
  else: imported.append(str(path.relative_to(ROOT)))
 print({'split':a.split,'imported':imported,'skipped':skipped})
if __name__=='__main__': main()
