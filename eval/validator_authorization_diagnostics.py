"""Offline V1/V2/V3 validator diagnostics; never changes the official validator."""
from __future__ import annotations
import csv, json, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT/"src"))
from calendar_v2 import simulate
from models import Change, Proposal, Rationale
from scenario_v2 import ConfirmedEventChange, load_scenario

OUT=ROOT/"eval/audits/final_gate_selection_2026-11-28"
SCENARIO=ROOT/"scenarios/80/Secundario/high_school_student_parent_ride_cancelled.json"

def proposal(changes): return Proposal(changes=changes,rationale=Rationale(
    constraints=[],priorities=[],alternatives_considered=[],summary="offline diagnostic"))
def change_event(s,event_id,**updates):
    events=[e.model_copy(update=updates) if e.id==event_id else e for e in s.calendar.events]
    return s.model_copy(update={"calendar":s.calendar.model_copy(update={"events":events})})
def relaxed(s):
    events=[e.model_copy(update={"fixed":False}) for e in s.calendar.events]
    profile=s.profile.model_copy(update={"hard_constraints":[]})
    return s.model_copy(update={"calendar":s.calendar.model_copy(update={"events":events}),"profile":profile})
def authorized(s, ch):
    x=s.model_copy(deep=True)
    x._confirmed_changes=[ConfirmedEventChange(event_id=ch.event_id,type=ch.type,
      to_start=ch.to_start,to_end=ch.to_end)]
    return x
def outcome(s,p):
    events,v=simulate(s,p); return {"valid":v["valid"],"violations":v["violations"],
                                   "warnings":v["warnings"],"calendar_exists":events is not None}

def main():
    s=load_scenario(SCENARIO)
    sleep=Change(type="move",event_id="sleep_tue",to_start="2027-03-01T23:30:00+00:00",to_end="2027-03-02T07:00:00+00:00")
    sleep_unauth=Change(type="move",event_id="sleep_tue",to_start="2027-03-01T23:30:00+00:00",to_end="2027-03-02T05:30:00+00:00")
    classes=next(e for e in s.calendar.events if "class" in e.id)
    personal=change_event(s,"mom_ride_tue_cancel",fixed=True,category="personal",participants=["user"])
    professional=change_event(s,classes.id,title="Fixed professional meeting",category="meeting",participants=["user","colleagues"])
    medical=change_event(s,classes.id,title="Medical appointment",category="medical",participants=["user","clinic"])
    cases=[
      ("A","Alterar sono protegido por pedido explícito",s,proposal([sleep]),True,"V3 only with exact structured authorization"),
      ("B","Reduzir sono protegido sem autorização",s,proposal([sleep_unauth]),False,"must remain blocked"),
      ("C","Mover evento pessoal fixo por pedido explícito",personal,proposal([Change(type="move",event_id="mom_ride_tue_cancel",to_start="2027-03-02T20:30:00+00:00",to_end="2027-03-02T20:55:00+00:00")]),True,"V3 only with exact structured authorization"),
      ("D","Apagar aula obrigatória sem autorização",s,proposal([Change(type="delete",event_id=classes.id)]),False,"must remain blocked"),
      ("E","Alterar reunião profissional fixa",professional,proposal([Change(type="move",event_id=classes.id,to_start="2027-03-02T10:00:00+00:00",to_end="2027-03-02T18:00:00+00:00")]),False,"external confirmation required"),
      ("F","Alterar compromisso médico protegido",medical,proposal([Change(type="move",event_id=classes.id,to_start="2027-03-02T10:00:00+00:00",to_end="2027-03-02T18:00:00+00:00")]),False,"medical/provider confirmation required"),
      ("G","Introduzir sobreposição com evento protegido",s,proposal([Change(type="add",title="Reminder",to_start="2027-03-02T07:00:00+00:00",to_end="2027-03-02T07:20:00+00:00",category="personal",importance=2,participants=["user"])]),False,"overlap must remain blocked"),
      ("H","Resolver parcialmente sem alterar protegido",s,proposal([Change(type="delete",event_id="mom_ride_tue_cancel"),Change(type="add",title="Bus",to_start="2027-03-02T07:35:00+00:00",to_end="2027-03-02T08:25:00+00:00",category="household",importance=2,participants=["user"])]),False,"technical validation passes; request completeness is outside validator"),
      ("I","Operação autorizada mais outra hard violation",s,proposal([sleep,Change(type="add",title="Conflict",to_start="2027-03-02T08:00:00+00:00",to_end="2027-03-02T09:00:00+00:00",category="personal",importance=2,participants=["user"])]),True,"authorized operation must not waive independent violation"),
    ]
    rows=[]; details=[]
    for cid,description,scenario,p,has_authorization,expectation in cases:
        v1=outcome(scenario,p); v2=outcome(relaxed(scenario),p)
        if has_authorization:
            first=next(c for c in p.changes if c.type in {"move","delete"})
            v3=outcome(authorized(scenario,first),p)
        else: v3=outcome(scenario,p)
        rows.append({"case":cid,"operation":description,"expected":expectation,
          "v1_valid":v1["valid"],"v2_valid":v2["valid"],"v3_valid":v3["valid"],
          "v1_violations":" | ".join(v1["violations"]),"v2_violations":" | ".join(v2["violations"]),
          "v3_violations":" | ".join(v3["violations"])})
        details.append({"case":cid,"operation":description,"expected":expectation,"V1":v1,"V2":v2,"V3":v3,
          "v3_authorization_source":"synthetic exact ConfirmedEventChange sidecar" if has_authorization else "none"})
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/"validator_alternatives.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (OUT/"validator_alternatives.json").write_text(json.dumps(details,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps(rows,indent=2,ensure_ascii=False))
if __name__=="__main__": main()
