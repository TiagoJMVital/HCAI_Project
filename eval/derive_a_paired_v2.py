"""Persist A-paired as a clearly derived, offline diagnostic from B iteration 0."""
from __future__ import annotations
import argparse,hashlib,json,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT/"src"))
from benchmark_v2 import atomic_json
from calendar_v2 import simulate
from final_dataset_v2 import combined_manifest,scenario_path
from frozen_test_b_v1 import load_and_verify
from models import Proposal
from rules import rule_based_decision
from run_completion_v2 import validate_completed_b_integrity
from run_paths_v2 import resolve_run_reference,run_result_path
from scenario_v2 import load_scenario

def derive(reference:Path, *, root:Path=ROOT, output_path:Path|None=None,
           require_frozen:bool=True)->Path:
 p=resolve_run_reference(root,reference); raw=p.read_bytes(); b=json.loads(raw); validate_completed_b_integrity(b)
 if require_frozen:
  frozen={row['scenario_id']:row for row in load_and_verify(root)['runs']}; selected=frozen.get(b['scenario_id'])
  if selected is None or selected['artifact_path']!=str(p.relative_to(root)) or selected['artifact_sha256']!=hashlib.sha256(raw).hexdigest():
   raise ValueError('A-paired source is not the frozen test B artifact')
 row=next(r for r in combined_manifest(root) if r['scenario_id']==b['scenario_id'])
 scenario=load_scenario(scenario_path(root,b['scenario_id'])); proposal=Proposal.model_validate(b['initial_proposal'])
 events,validation=simulate(scenario,proposal); decision=None; reasons=[]
 if validation['valid']: decision,reasons=rule_based_decision(proposal,scenario.calendar.events,validation['violations'])
 out=output_path or run_result_path(root,b['scenario_id'],b['run_id'],'A_paired',manifest_row=row)
 if out.exists():raise FileExistsError(out)
 record={'schema_version':'2.0','configuration':'A_paired','display_configuration':'A-paired','derived_from_configuration':'B',
  'interpretation':'first B proposal before Critic feedback; not an independent A run',
  'scenario_id':b['scenario_id'],'family':b['family'],'profile_id':b['profile_id'],'split':b['split'],
  'run_id':b['run_id'],'generated_at':datetime.now(timezone.utc).isoformat(),
  'source_b_path':str(p.relative_to(root)),'source_b_sha256':hashlib.sha256(raw).hexdigest(),
  'proposal':b['initial_proposal'],'validation':validation,'decision':decision,'reasons':reasons,
  'status':'proposal_ready' if validation['valid'] else 'invalid_proposal'}
 atomic_json(out,record); return out
def main():
 a=argparse.ArgumentParser(description=__doc__); a.add_argument('--from-b',type=Path,required=True); print(derive(a.parse_args().from_b))
if __name__=='__main__': main()
