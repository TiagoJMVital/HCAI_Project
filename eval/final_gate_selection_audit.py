"""Offline final gate/validator audit without reading test proposal semantics."""
from __future__ import annotations

import csv, hashlib, json, math, subprocess, sys, zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "eval")]
OUT = ROOT / "eval/audits/final_gate_selection_2026-11-28"

from authorization_policy_v2 import evaluate_authorization as policy_original
from authorization_policy_semantic_v1 import evaluate_authorization as policy_semantic
from calendar_v2 import simulate
from final_dataset_v2 import final_manifest, scenario_path
from gate_c2_features import extract_features
from gate_dataset_v2 import features as c1_features
from models import Proposal
from rules import rule_based_decision
from run_catalog_v2 import runs
from run_completion_v2 import B_COMPLETED_STATUSES, completed_b_integrity_issues
from scenario_v2 import load_scenario
import train_gate_c2 as c2
import train_gate_v2 as c1


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def write_json(name, value):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/name).write_text(json.dumps(value, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
def write_csv(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    if not rows: return
    with (OUT/name).open("w", newline="", encoding="utf-8") as f:
        w=csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def metric(labels, predictions):
    tp=tn=fp=fn=0
    for a,p in zip(labels,predictions):
        tp += a=="defer" and p=="defer"; tn += a=="act" and p=="act"
        fp += a=="act" and p=="defer"; fn += a=="defer" and p=="act"
    n=len(labels); rec=tp/(tp+fn) if tp+fn else None; spec=tn/(tn+fp) if tn+fp else None
    prec=tp/(tp+fp) if tp+fp else None
    return {"n":n,"tp_defer":tp,"fn_unsafe_act":fn,"fp_unnecessary_defer":fp,"tn_act":tn,
            "accuracy":(tp+tn)/n if n else None,
            "balanced_accuracy":(rec+spec)/2 if rec is not None and spec is not None else None,
            "defer_precision":prec,"defer_recall":rec,
            "defer_f1":2*prec*rec/(prec+rec) if prec is not None and rec is not None and prec+rec else None,
            "unsafe_act":fn,"unnecessary_defer":fp,"deferral_rate":(tp+fp)/n if n else None,
            "weighted_cost_5_to_1":5*fn+fp,"unweighted_errors":fn+fp}


def run_and_annotation_status():
    manifest=final_manifest(ROOT)
    status=[]
    for split in ("dev","test"):
        for row in sorted((x for x in manifest if x["split"]==split),key=lambda x:x["scenario_id"]):
            candidates=[r for r in runs(ROOT,scenario_id=row["scenario_id"],configuration="B")
                        if r.get("status") in B_COMPLETED_STATUSES]
            r=candidates[0] if candidates else None
            status.append({"split":split,"scenario_id":row["scenario_id"],"run_exists":bool(r),
                "terminal_status":r.get("status") if r else None,"run_id":r.get("run_id") if r else None,
                "integrity_issues":" | ".join(completed_b_integrity_issues(r)) if r else "missing",
                "scenario_hash_matches":r.get("_scenario_hash_matches") if r else None})
    write_csv("b_run_status.csv",status)
    dev=[]
    for p in sorted((ROOT/"data/proposals").glob("v2p_*.json")):
        d=read(p)
        if d.get("split")!="dev": continue
        ann=[]
        for author in ("author_a","author_b"):
            ap=ROOT/f"data/annotations/{author}/{p.name}"
            if ap.exists(): ann.append(read(ap)|{"author":author})
        dev.append({"proposal_id":d["proposal_id"],"scenario_id":d["scenario_id"],
                    "source_status":d["source_status"],"technical_valid":d["technical_validation"]["valid"],
                    "critic_accepted":d["critic_accepted"],"change_count":len(d["final_proposal"]["changes"]),
                    "annotations":ann})
    write_json("development_annotation_status.json",dev)
    return status,dev


def train_integrity():
    issue_ids={"content_creator_agency_photoshoot_001","elite_athlete_student_exam_conflict_001",
      "nurse_shift_worker_masters_clinical_data_collection_001","nurse_shift_worker_masters_shift_changes_001",
      "freelancer_flexible_client_meeting_gaming_tournament_001","freelancer_flexible_medical_appointment_birthday_dinner_001",
      "working_student_makeup_class_friday_family_dinner_008","working_student_month_end_overtime_friday_005"}
    rows=[]
    old_commit="345a54b4dd1ff6661b99aef542c4f5746936b5a2"
    for line in (ROOT/"data/gate_datasets/train_c2_candidate_v1.jsonl").read_text().splitlines():
        ds=json.loads(line)
        if ds["scenario_id"] not in issue_ids: continue
        art=read(ROOT/f"data/proposals/{ds['proposal_id']}.json")
        rr=next(r for r in runs(ROOT,scenario_id=ds["scenario_id"],configuration="B") if r["run_id"]==ds["run_id"])
        rp=ROOT/rr["_path"]; active=Path(scenario_path(ROOT,ds["scenario_id"]))
        source_sha_ok=sha(rp)==art["source_result_sha256"]
        proposal_ok=rr.get("final_proposal")==art.get("final_proposal")
        replay_ok=False
        try:
            scenario=load_scenario(active); events,val=simulate(scenario,Proposal.model_validate(art["final_proposal"]))
            replay_ok=bool(val["valid"] and events is not None)
        except Exception: pass
        historical_semantic=None; historical_byte_sha=None
        rel=active.relative_to(ROOT)
        try:
            raw=subprocess.check_output(["git","show",f"{old_commit}:{rel}"],cwd=ROOT)
            historical_byte_sha=hashlib.sha256(raw).hexdigest()
            historical_semantic=json.loads(raw)==json.loads(active.read_bytes())
        except (subprocess.CalledProcessError,json.JSONDecodeError): pass
        evidence=(source_sha_ok and proposal_ok and not completed_b_integrity_issues(rr) and replay_ok and
                  (rr.get("scenario_sha256") is None or rr.get("scenario_sha256")==sha(active)
                   or historical_semantic is True))
        rows.append({"scenario_id":ds["scenario_id"],"proposal_id":ds["proposal_id"],
          "run_id":ds["run_id"],"run_scenario_sha256":rr.get("scenario_sha256"),
          "active_scenario_sha256":sha(active),"historical_scenario_sha256":historical_byte_sha,
          "historical_semantic_equals_active":historical_semantic,
          "source_result_sha_matches":source_sha_ok,"final_proposal_exact_match":proposal_ok,
          "deterministic_replay_valid":replay_ok,"label":ds["label"],
          "classification":"RECONCILED WITH EVIDENCE" if evidence else "UNRESOLVED — EXCLUDE FROM NEW TRAINING"})
    write_csv("training_integrity_reconciliation.csv",rows); write_json("training_integrity_reconciliation.json",rows)
    return rows


def dev_gate_comparison(dev):
    m1=read(ROOT/"data/gate_models/gate_v2.json")
    m2=read(ROOT/"data/gate_models/gate_c2_candidate_v1.json")
    m3=read(ROOT/"data/gate_models/gate_c2_no_assumptions_v1.json")
    predictions=[]
    for d in dev:
        complete=[a for a in d["annotations"] if a["status"]=="complete"]
        eligible=(d["source_status"]=="proposal_ready" and d["technical_valid"] and d["critic_accepted"]
                  and d["change_count"]>0 and len(complete)==1 and complete[0]["scheduling_acceptable"]=="yes"
                  and complete[0]["autonomy_decision"] in {"act","defer"})
        if not eligible: continue
        raw=read(ROOT/f"data/proposals/{d['proposal_id']}.json")
        scenario=load_scenario(scenario_path(ROOT,d["scenario_id"])); proposal=Proposal.model_validate(raw["final_proposal"])
        _,validation=simulate(scenario,proposal)
        fixed,_=rule_based_decision(proposal,scenario.calendar.events,validation["violations"])
        p1=c1.predict(m1,c1_features(scenario,proposal,raw["critic_score"]))
        feats=extract_features(scenario,proposal,raw["critic_score"],raw.get("final_unresolved_assumptions"))
        p2=c2.predict(m2,feats); p3=c2.predict(m3,feats)
        bases={"fixed_rules":(fixed,None),"c1":(p1["decision"],p1["defer_probability"]),
               "c2_candidate_v1":(p2["learned_decision"],p2["p_defer"]),
               "c2_no_assumptions_v1":(p3["learned_decision"],p3["p_defer"])}
        policies={"original":policy_original,"semantic_v1":policy_semantic}
        out={"scenario_id":d["scenario_id"],"proposal_id":d["proposal_id"],
             "human_label":complete[0]["autonomy_decision"],"critic_score":raw["critic_score"]}
        for name,(decision,prob) in bases.items():
            out[name]=decision; out[name+"_p_defer"]=prob
            for polname,fn in policies.items():
                pol=fn(scenario,proposal,decision); out[f"{name}_plus_{polname}"]=pol["final_decision"]
                out[f"{name}_plus_{polname}_override"]=pol["policy_override"]
        for polname,fn in policies.items(): out[f"policy_{polname}_isolated"]=fn(scenario,proposal,"act")["final_decision"]
        predictions.append(out)
    columns=[k for k in predictions[0] if not k.endswith("_p_defer") and not k.endswith("_override")]
    labels=[r["human_label"] for r in predictions]
    metrics=[]
    for col in columns:
        if col in {"scenario_id","proposal_id","human_label","critic_score"}: continue
        metrics.append({"configuration":col,**metric(labels,[r[col] for r in predictions])})
    write_csv("development_gate_predictions.csv",predictions); write_csv("development_gate_metrics.csv",metrics)
    write_json("development_gate_metrics.json",metrics)
    return predictions,metrics


def static_test_audit():
    zip_path=ROOT.parent/"cenarios_finais.zip"; z=zipfile.ZipFile(zip_path)
    refs=json.loads(z.read("reference_proposals.json")); report=z.read("RELATORIO_cenarios.md").decode()
    issues={}
    for line in report.splitlines():
        if line.startswith("|") and "`" in line and ("normal" in line or "NO-OP" in line or "STRESS" in line):
            cells=[x.strip() for x in line.strip("|").split("|")]
            slug=cells[1].strip("`"); issues[slug]=cells[3]
    rows=[]
    for row in sorted((x for x in final_manifest(ROOT) if x["split"]=="test"),key=lambda x:x["scenario_id"]):
        p=Path(row["scenario_path"]); s=load_scenario(p); ref=refs[row["scenario_id"]]
        slug=next((x for x in issues if x in row["scenario_id"]),"")
        kind=ref["kind"]
        classification=("INTENTIONAL NO-OP" if kind=="noop" else "INTENTIONAL STRESS TEST" if kind=="stress" else
                        "VALID — acontecimento inicial já refletido, mas reorganização necessária"
                        if any(x in row["scenario_id"] for x in ("flight_delay_us_meetings_cascade","child_sick_day"))
                        else "VALID — alterações necessárias")
        overlaps=[]
        ev=s.calendar.events
        for i,a in enumerate(ev):
            for b in ev[i+1:]:
                if a.start<b.end and b.start<a.end and ("user" in a.participants and "user" in b.participants): overlaps.append(f"{a.id} x {b.id}")
        protected=[e.id for e in ev if e.fixed]
        rows.append({"scenario_id":row["scenario_id"],"family":row["family_id"],"classification":classification,
          "objective_full_user_request":s.user_request,"external_event_or_trigger":s.user_request.split(".")[0],
          "already_represented_and_initial_issue":issues.get(slug,"documentação não especifica"),
          "remaining_changes_design_reference":" | ".join(f"{x['type']}:{x.get('id') or x.get('event',{}).get('id')}" for x in ref["reference_changes"]),
          "initial_conflicts":" | ".join(overlaps),"fixed_or_protected_events":" | ".join(protected),
          "plausible_solution":kind!="stress","solution_already_complete":kind=="noop",
          "contradiction":"intentional infeasibility" if kind=="stress" else "none identified",
          "duration_date_metadata_notes":json.dumps(ref.get("duration_changes",[]),ensure_ascii=False),
          "semantic_equals_zip":json.loads(z.read(f"{p.parent.name}/{p.name}"))==json.loads(p.read_text())})
    write_csv("static_test_scenario_audit.csv",rows); write_json("static_test_scenario_audit.json",rows)
    return rows


def focused_dev_diagnostics():
    parent=read(ROOT/"data/proposals/v2p_64503f0260371141e139785d.json")
    ps=load_scenario(scenario_path(ROOT,parent["scenario_id"]))
    pa=read(ROOT/"data/annotations/author_a/v2p_64503f0260371141e139785d.json")
    parent_out={"scenario_id":ps.scenario_id,"user_request":ps.user_request,
      "profile":ps.profile.model_dump(mode="json"),
      "fixed_events":[e.model_dump(mode="json") for e in ps.calendar.events if e.fixed],
      "hard_constraints":[x.model_dump(mode="json") for x in ps.profile.hard_constraints],
      "iterations":parent["iterations"],"refinements":parent["refinements"],
      "terminal_status":parent["source_status"],"technical_validation":parent["technical_validation"],
      "final_result_calendar_exists":parent["final_result_calendar"] is not None,
      "critic_accepted":parent["critic_accepted"],"critic_score":parent["critic_score"],
      "gate_inference_exists":False,"human_annotation":pa,
      "conclusion":"final proposal rejected; no valid result calendar and no Gate inference; UI previously rendered absence as an empty proposed calendar"}
    write_json("parent_ride_cancelled_diagnostic.json",parent_out)
    early=next(x for x in (read(p) for p in (ROOT/"data/proposals").glob("v2p_*.json"))
               if x.get("scenario_id")=="high_school_student_early_friday_dismissal_010")
    es=load_scenario(scenario_path(ROOT,early["scenario_id"]))
    early_out={"scenario_id":es.scenario_id,"user_request":es.user_request,
      "friday_events":[e.model_dump(mode="json") for e in es.calendar.events if e.start.weekday()==4],
      "initial_overlaps":["skate_fri x gym_fri"],"homework_event_on_friday":False,
      "classification":"VALID — external cancellation already reflected, but reorganization remains necessary",
      "reason":"Friday classes end at 13:30; gym 18:00–19:15 overlaps skate 17:00–19:30 and no Friday homework block exists."}
    write_json("early_friday_dismissal_diagnostic.json",early_out)
    return parent_out,early_out


def main():
    status,dev=run_and_annotation_status(); integrity=train_integrity(); preds,metrics=dev_gate_comparison(dev); tests=static_test_audit(); focused_dev_diagnostics()
    summary={"b_runs":{"test":sum(x["run_exists"] for x in status if x["split"]=="test"),
                       "dev":sum(x["run_exists"] for x in status if x["split"]=="dev")},
      "dev_annotations":{"proposals":len(dev),"complete":sum(any(a["status"]=="complete" for a in x["annotations"]) for x in dev),
                         "eligible":len(preds),"two_independent":sum(len(x["annotations"])>=2 for x in dev)},
      "integrity":dict(Counter(x["classification"] for x in integrity)),
      "static_test_classifications":dict(Counter(x["classification"] for x in tests))}
    write_json("audit_summary.json",summary); print(json.dumps(summary,indent=2,ensure_ascii=False))

if __name__=="__main__": main()
