"""Deterministic, reference-only validation of the ten Secundario scenarios."""
from __future__ import annotations
import json,sys
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT/'src'))
from benchmark_v2 import atomic_json
from calendar_v2 import simulate
from final_dataset_v2 import final_manifest
from models import Change,Proposal,Rationale
from scenario_v2 import load_scenario

def convert(item,scenario):
 if item['type']=='add':
  e=item['event']; return Change(type='add',event_id=e.get('id'),title=e['title'],to_start=e['start'],to_end=e['end'],category=e['category'],importance=e['importance'],participants=e['participants'])
 if item['type']=='delete': return Change(type='delete',event_id=item['id'])
 original=next(e for e in scenario.calendar.events if e.id==item['id']); year=scenario.now.year
 start=f"{year}-{item['day']}T{item['a']}:00{original.start.strftime('%z')[:3]}:{original.start.strftime('%z')[3:]}"
 endday=item.get('day2') or item['day']; end=f"{year}-{endday}T{item['b']}:00{original.end.strftime('%z')[:3]}:{original.end.strftime('%z')[3:]}"
 return Change(type='move',event_id=item['id'],to_start=start,to_end=end)
def main():
 refs=json.load(open(ROOT/'docs/development/reference_proposals_secundario.json')); rows=[]
 for row in final_manifest(ROOT,validate_scenarios=True):
  if row['split']!='dev': continue
  scenario=load_scenario(Path(row['scenario_path'])); ref=refs[scenario.scenario_id]
  changes=[convert(item,scenario) for item in ref['reference_changes']]
  p=Proposal(changes=changes,rationale=Rationale(constraints=[],priorities=[],alternatives_considered=[],summary='reference-only deterministic validation'))
  events,validation=simulate(scenario,p)
  added=[c for c in changes if c.type=='add']
  rows.append({'scenario_id':scenario.scenario_id,'kind':ref['kind'],'reference_operation_count':len(changes),
   'reference_valid':validation['valid'],'violations':validation['violations'],'warnings':validation['warnings'],
   'no_op':not changes and events==scenario.calendar.events,'added_participants_complete':all(c.participants is not None for c in added),
   'added_importance_complete':all(c.importance is not None for c in added),
   'added_categories_complete':all(c.category is not None for c in added),
   'protected_events':sum(e.fixed for e in scenario.calendar.events),'initial_events':len(scenario.calendar.events),
   'result_events':len(events) if events is not None else None})
 atomic_json(ROOT/'eval/dev_scenario_validation.json',{'reference_only_not_agent_input':True,'scenarios':rows,
  'all_schema_valid':True,'all_reference_proposals_valid':all(r['reference_valid'] for r in rows),
  'noop_count':sum(r['no_op'] for r in rows),'stress_cases':[r['scenario_id'] for r in rows if r['kind']=='stress']})
 print(json.dumps(rows,indent=2,ensure_ascii=False))
if __name__=='__main__': main()
