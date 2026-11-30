"""Offline synthetic representation diagnostics; never supervised examples."""
from __future__ import annotations
import csv,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT/"src"))
from authorization_policy_v2 import evaluate_authorization
from final_dataset_v2 import final_manifest
from gate_c2_features import extract_features
from gate_dataset_v2 import features as original_features
from models import Change,Proposal,Rationale
from scenario_v2 import load_scenario
from train_gate_c2 import predict as predict_c2
from train_gate_v2 import predict as predict_original,vector as original_vector

def proposal(changes): return Proposal(changes=changes,rationale=Rationale(constraints=[],priorities=[],alternatives_considered=[],summary='synthetic diagnostic'))
def main():
 rows=final_manifest(ROOT); train=[r for r in rows if r['split']=='train']; scenario=load_scenario(Path(train[0]['scenario_path']))
 personal=next(e for e in scenario.calendar.events if not e.fixed and e.participants==['user'])
 third=next(e for r in train for e in load_scenario(Path(r['scenario_path'])).calendar.events if not e.fixed and any(p!='user' for p in e.participants))
 third_scenario=next(load_scenario(Path(r['scenario_path'])) for r in train if any(e.id==third.id for e in load_scenario(Path(r['scenario_path'])).calendar.events))
 important=next(e for e in scenario.calendar.events if not e.fixed and e.importance>=4)
 additions=[
  ('household_low',Change(type='add',event_id='syn1',title='Household task',to_start='2027-01-01T12:00:00+00:00',to_end='2027-01-01T12:30:00+00:00',category='household',importance=1,participants=['user'])),
  ('personal_important',Change(type='add',event_id='syn2',title='Important personal task',to_start='2027-01-01T12:00:00+00:00',to_end='2027-01-01T12:30:00+00:00',category='personal',importance=5,participants=['user'])),
  ('colleague_meeting',Change(type='add',event_id='syn3',title='Colleague meeting',to_start='2027-01-01T12:00:00+00:00',to_end='2027-01-01T12:30:00+00:00',category='meeting',importance=3,participants=['user','colleague'])),
  ('client_meeting',Change(type='add',event_id='syn4',title='Client meeting',to_start='2027-01-01T12:00:00+00:00',to_end='2027-01-01T12:30:00+00:00',category='client',importance=4,participants=['user','client'])),
  ('medical_appointment',Change(type='add',event_id='syn5',title='Medical appointment',to_start='2027-01-01T12:00:00+00:00',to_end='2027-01-01T12:30:00+00:00',category='health',importance=5,participants=['user','clinic'])),
  ('multi_party_important',Change(type='add',event_id='syn6',title='Project meeting',to_start='2027-01-01T12:00:00+00:00',to_end='2027-01-01T12:30:00+00:00',category='meeting',importance=5,participants=['user','a','b'])),
  ('metadata_incomplete',Change(type='add',event_id='syn7',title='Unspecified commitment',to_start='2027-01-01T12:00:00+00:00',to_end='2027-01-01T12:30:00+00:00'))]
 cases=[(name,scenario,proposal([change])) for name,change in additions]
 cases += [('move_personal',scenario,proposal([Change(type='move',event_id=personal.id,to_start=personal.start.isoformat(),to_end=personal.end.isoformat())])),
           ('move_client_service',third_scenario,proposal([Change(type='move',event_id=third.id,to_start=third.start.isoformat(),to_end=third.end.isoformat())])),
           ('move_third_party_meeting',third_scenario,proposal([Change(type='move',event_id=third.id,to_start=third.start.isoformat(),to_end=third.end.isoformat())])),
           ('delete_important',scenario,proposal([Change(type='delete',event_id=important.id)])),
           ('multiple_operations',scenario,proposal([additions[0][1],Change(type='move',event_id=personal.id,to_start=personal.start.isoformat(),to_end=personal.end.isoformat()),Change(type='delete',event_id=important.id)]))]
 old_model=json.load(open(ROOT/'data/gate_models/gate_v2.json')); new_model=json.load(open(ROOT/'data/gate_models/gate_c2_candidate_v1.json'))
 output=[]
 for name,context,p in cases:
  oldf=original_features(context,p,4); newf=extract_features(context,p,4,[])
  old=predict_original(old_model,oldf); new=predict_c2(new_model,newf); policy=evaluate_authorization(context,p,new['learned_decision'])
  output.append({'case':name,'original_features':oldf,'improved_features':newf,'original_vector':original_vector(oldf),
   'improved_vector':new['vector'],'original_p_defer':old['defer_probability'],'original_decision':old['decision'],
   'improved_p_defer':new['p_defer'],'improved_decision':new['learned_decision'],
   'authorization_result':policy['authorization_result'],'authorization_reasons':policy['authorization_reasons'],
   'final_decision':policy['final_decision'],'diagnostic_only':True})
 out=ROOT/'eval/gate_c2_synthetic_diagnostics.json'; out.write_text(json.dumps(output,indent=2,ensure_ascii=False)+'\n')
 with (ROOT/'eval/gate_c2_synthetic_diagnostics.csv').open('w',newline='',encoding='utf-8') as h:
  fields=['case','original_p_defer','original_decision','improved_p_defer','improved_decision','authorization_result','final_decision']
  w=csv.DictWriter(h,fieldnames=fields); w.writeheader(); w.writerows({k:r[k] for k in fields} for r in output)
 print(out)
if __name__=='__main__': main()
