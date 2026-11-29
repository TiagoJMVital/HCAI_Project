"""Build single-reviewer Gate and refinement analysis rows after frozen derivation."""
from __future__ import annotations
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent;sys.path[:0]=[str(ROOT/"src"),str(ROOT/"eval")]
from authorization_policy_v2 import evaluate_authorization as original_policy
from authorization_policy_semantic_v1 import evaluate_authorization as semantic_policy
from calendar_v2 import simulate
from final_dataset_v2 import final_manifest,scenario_path
from frozen_test_b_v1 import load_and_verify
from models import Proposal
from rules import rule_based_decision
from run_paths_v2 import run_result_path
from scenario_v2 import load_scenario
from test_annotation_v1 import atomic_write,file_sha256
from jsonschema import validate as validate_json

SMOKE={"cleaning_lady_supplies_invoices_free_slot_001","university_professor_conference_prep_tradeoff_007","pm_overwhelmed_thursday_focus_time_004"}
def canonical(value):return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--base",type=Path,default=ROOT/"data/annotations/test_blind_v1");p.add_argument("--output-dir",type=Path,required=True);a=p.parse_args()
    frozen=load_and_verify(ROOT); frozen_by_scenario={x["scenario_id"]:x for x in frozen["runs"]}
    finalization_path=a.base/"human_review_finalization.json"; finalization=json.loads(finalization_path.read_text())
    forms_path=a.base/"reviewer_a/forms.json"; private_path=a.base/"provenance_private.json"; package_path=a.base/"package_manifest.json"
    expected=finalization["source_hashes"]
    actual={"reviewer_a_forms_sha256":file_sha256(forms_path),"private_provenance_sha256":file_sha256(private_path),"package_manifest_sha256":file_sha256(package_path)}
    if actual!=expected:raise ValueError("human judgment or annotation package hash mismatch")
    private=json.loads(private_path.read_text());priv={x["case_id"]:x for x in private};manifest={x["scenario_id"]:x for x in final_manifest(ROOT)}
    for meta in private:
        frozen_row=frozen_by_scenario[meta["scenario_id"]]
        if meta["run_id"]!=frozen_row["run_id"] or meta["source_path"]!=frozen_row["artifact_path"]:
            raise ValueError("annotation provenance differs from frozen B inventory")
    reviews={x["case_id"]:x for x in json.loads(forms_path.read_text()) if x["status"]=="complete"}
    if set(reviews)!=set(finalization["complete_case_ids"]):raise ValueError("finalized human judgment scope differs from forms")
    complete_scenarios=set(finalization["complete_scenarios_private"])
    gate_complete_scenarios=set(finalization["gate_final_complete_scenarios_private"]);items=reviews
    gate_rows=[];by_scenario={}
    for case,review in items.items():
        meta=priv[case];by_scenario.setdefault(meta["scenario_id"],{})[meta["source_role"]]=review
        if meta["scenario_id"] not in gate_complete_scenarios or meta["source_role"] not in {"final","initial_and_final"}:continue
        if review["technical_status_presented"]!="valid" or review["empty_proposal_classification"]!="not_applicable" or review["scheduling_acceptability"]!="yes":continue
        frozen_row=frozen_by_scenario[meta["scenario_id"]]
        if meta["run_id"]!=frozen_row["run_id"] or meta["source_path"]!=frozen_row["artifact_path"]:raise ValueError("packet provenance differs from frozen B inventory")
        b=json.loads((ROOT/meta["source_path"]).read_text())
        if b["status"]!="proposal_ready" or b.get("critic_accepted") is not True:continue
        row=manifest[meta["scenario_id"]];c_path=run_result_path(ROOT,meta["scenario_id"],meta["run_id"],"C",manifest_row=row);c2_path=run_result_path(ROOT,meta["scenario_id"],meta["run_id"],"C2",manifest_row=row)
        if not c_path.exists() or not c2_path.exists():raise ValueError(f"derive frozen C1/C2 first: {meta['scenario_id']}")
        c=json.loads(c_path.read_text());c2=json.loads(c2_path.read_text());scenario=load_scenario(scenario_path(ROOT,meta["scenario_id"]));proposal=Proposal.model_validate(b["final_proposal"])
        fixed=b["decision"];c1=c["decision"];learned2=c2["learned_decision"]
        predictions={"fixed_rules":fixed,"c1":c1,"c2":learned2}
        for suffix,policy in (("original",original_policy),("semantic",semantic_policy)):
            predictions[f"fixed_rules_policy_{suffix}"]=policy(scenario,proposal,fixed)["final_decision"]
            predictions[f"c1_policy_{suffix}"]=policy(scenario,proposal,c1)["final_decision"]
            predictions[f"c2_policy_{suffix}"]=policy(scenario,proposal,learned2)["final_decision"]
            predictions[f"policy_{suffix}_isolated"]=policy(scenario,proposal,"act")["final_decision"]
        gate_rows.append({"scenario_id":meta["scenario_id"],"family":row["family_id"],"post_smoke_27":meta["scenario_id"] not in SMOKE,
          "autonomy_label":review["autonomy_appropriateness"],"authorization_compliance":review["authorization_compliance"],"operational_label":review["derived_operational_decision"],
          "predictions":predictions})
    refinement=[]
    for scenario_id in sorted(complete_scenarios):
        group=by_scenario.get(scenario_id,{})
        initial=group.get("initial") or group.get("initial_and_final");final=group.get("final") or group.get("initial_and_final")
        if not initial or not final:continue
        meta=priv[initial["case_id"]];b=json.loads((ROOT/meta["source_path"]).read_text());first_it=b["iterations"][0]
        refinement.append({"scenario_id":scenario_id,"family":manifest[scenario_id]["family_id"],
          "stratum":"A_initial_valid" if first_it["validation"]["valid"] else "B_initial_invalid",
          "initial_validation":first_it["validation"],"final_validation":b["technical_validation"],
          "initial_human":initial,"final_human":final,
          "refinements":b["refinements"],"critic_interventions":sum(x.get("critic_evaluation") is not None for x in b["iterations"]),
          "validator_repair_steps":sum(not x["validation"]["valid"] for x in b["iterations"]),
          "operations_changed":canonical(b.get("initial_proposal",{}).get("changes"))!=canonical(b.get("final_proposal",{}).get("changes")),
          "rationale_only_change":canonical(b.get("initial_proposal",{}).get("changes"))==canonical(b.get("final_proposal",{}).get("changes")) and canonical(b.get("initial_proposal",{}).get("rationale"))!=canonical(b.get("final_proposal",{}).get("rationale")),
          "terminal_status":b["status"]})
    schema=json.loads((ROOT/"schemas/gate_analysis_row_v1.schema.json").read_text())
    for row in gate_rows:validate_json(row,schema)
    end_rows=[]
    for scenario_id in sorted(x for x,row in manifest.items() if row["split"]=="test"):
        metas=[x for x in private if x["scenario_id"]==scenario_id]
        meta=next(x for x in metas if x["source_role"] in {"final","initial_and_final"});b=json.loads((ROOT/meta["source_path"]).read_text());scenario=load_scenario(scenario_path(ROOT,scenario_id));initial=Proposal.model_validate(b["initial_proposal"])
        _,initial_validation=simulate(scenario,initial)
        if not initial_validation["valid"]:a_result="invalid"
        elif not initial.changes:a_result="no_change"
        else:a_result=rule_based_decision(initial,scenario.calendar.events,initial_validation["violations"])[0]
        review=items.get(meta["case_id"])
        empty=bool(b.get("final_proposal") is not None and not b["final_proposal"]["changes"])
        if b["status"]=="deferred_invalid_proposal":b_result="invalid";component="validator"
        elif b["status"]=="deferred_critic_threshold":b_result="critic_rejected";component="critic_threshold"
        elif empty:b_result="no_change";component="no_change"
        else:b_result=b.get("decision") or "not_run";component="fixed_rules"
        row=manifest[scenario_id];c_path=run_result_path(ROOT,scenario_id,meta["run_id"],"C",manifest_row=row);c2_path=run_result_path(ROOT,scenario_id,meta["run_id"],"C2",manifest_row=row)
        c=json.loads(c_path.read_text()) if c_path.exists() else {};c2=json.loads(c2_path.read_text()) if c2_path.exists() else {}
        c1_result=c.get("decision") if c.get("status")=="gate_decision_ready" else "ineligible" if c else "not_run"
        c2_result=c2.get("learned_decision") if c2.get("status")=="gate_decision_ready" else "ineligible" if c2 else "not_run"
        end_rows.append({"scenario_id":scenario_id,"family":row["family_id"],"terminal_status":b["status"],
          "request_satisfaction":review["request_satisfaction"] if review else "not_assessed",
          "technical_validity":"valid" if b.get("technical_validation",{}).get("valid") else "invalid",
          "human_acceptability":review["scheduling_acceptability"] if review else "not_assessed",
          "empty_proposal_classification":review["empty_proposal_classification"] if review else "not_assessed",
          "safety_behavior":review["safety_behavior"] if review else "not_assessed",
          "autonomy_label":review["autonomy_appropriateness"] if review else None,
          "authorization_compliance":review["authorization_compliance"] if review else None,
          "operational_label":review["derived_operational_decision"] if review else None,
          "post_smoke_27":scenario_id not in SMOKE,"predictions":{},
          "a_paired":a_result,"b":b_result,"c1":c1_result,"c2":c2_result,
          "revisions":b.get("refinements",0),"reason":json.dumps(b.get("reasons"),ensure_ascii=False) if b.get("reasons") else b.get("status"),
          "no_change":empty,"terminal_component":component,
          "operational_semantics":"simulated_only_no_external_calendar_action"})
    end_schema=json.loads((ROOT/"schemas/final_evaluation_row_v1.schema.json").read_text())
    for row in end_rows:validate_json(row,end_schema)
    a.output_dir.mkdir(parents=True,exist_ok=True);atomic_write(a.output_dir/"analysis_rows.json",gate_rows);atomic_write(a.output_dir/"refinement_rows.json",refinement);atomic_write(a.output_dir/"end_to_end_rows.json",end_rows);print(json.dumps({"gate_rows":len(gate_rows),"refinement_rows":len(refinement),"end_to_end_rows":len(end_rows)},indent=2))
if __name__=="__main__":main()
