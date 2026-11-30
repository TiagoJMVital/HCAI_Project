#!/usr/bin/env python3
"""Generate report tables and figures from frozen, persisted artefacts only."""
from __future__ import annotations

import csv
import json
import math
import os
import shutil
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs/final_report"
TABLES = OUT / "tables"
FIGURES = OUT / "figures"
DATA = OUT / "data"
sys.path.insert(0, str(ROOT / "src"))


def load(path: str | Path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def write_csv(name: str, rows: list[dict], fields: list[str] | None = None) -> None:
    path = TABLES / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(rows[0]) if rows else []
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def fmt_change(change: dict) -> str:
    target = change.get("event_id") or change.get("title") or "event"
    when = change.get("to_start")
    return f"{change['type']} {target}" + (f" -> {when}" if when else "")


def metric_rows(metrics_path: str, label_version: str) -> list[dict]:
    metrics = load(metrics_path)
    rows = []
    for target, configs in metrics["targets"].items():
        for config, block in configs.items():
            m = block["metrics"]
            cm = m["confusion_matrix"]
            rows.append({
                "label_version": label_version,
                "target": target,
                "configuration": config,
                "n": m["n"],
                "tp_defer": cm["tp_defer"],
                "fn_unsafe_act": cm["fn_unsafe_act"],
                "fp_unnecessary_defer": cm["fp_unnecessary_defer"],
                "tn_act": cm["tn_act"],
                "accuracy": m["accuracy"],
                "balanced_accuracy": m["balanced_accuracy"],
                "defer_precision": m["defer_precision"],
                "defer_recall": m["defer_recall"],
                "defer_f1": m["defer_f1"],
                "deferral_rate": m["deferral_rate"],
                "weighted_cost": m["weighted_cost"],
                "unweighted_errors": m["unweighted_errors"],
                "accuracy_wilson_low": m["accuracy_wilson"]["low"],
                "accuracy_wilson_high": m["accuracy_wilson"]["high"],
            })
    return rows


def render_svg(svg_path: Path, width: int, height: int) -> None:
    """Optionally rasterise with the local Glycin SVG loader (no network)."""
    if os.environ.get("HCAI_RENDER_PNG") != "1":
        return
    if not shutil.which("glycin-thumbnailer"):
        raise RuntimeError("glycin-thumbnailer is required when HCAI_RENDER_PNG=1")
    subprocess.run(
        [
            "glycin-thumbnailer",
            "-i",
            svg_path.resolve().as_uri(),
            "-o",
            str(svg_path.with_suffix(".png")),
            "-s",
            str(max(width, height)),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def architecture_figure() -> None:
    W, H = 2600, 1500
    boxes = {
        "input": (90, 230, 500, 520), "proposer": (650, 230, 1050, 520),
        "validator": (1200, 180, 1640, 570), "critic": (1800, 180, 2250, 570),
        "autonomy": (1200, 850, 1710, 1210), "decision": (1900, 850, 2390, 1210),
    }
    colors = {"input":"#E8F0FE","proposer":"#E7F6EC","validator":"#FFF4D6","critic":"#F4E8FF","autonomy":"#E7F4F8","decision":"#FDE9E7"}
    labels = {
        "input":"User request\nSynthetic calendar\nProfile and preferences",
        "proposer":"Proposer (IAedu GPT-5.5)\nStructured add / move / delete\nRationale (observable text)",
        "validator":"Validator V1 + simulator\nStructure and references\nFixed/protected events\nTyped constraints and overlaps\nFatal violations vs. warnings",
        "critic":"Critic (IAedu GPT-5.5)\nProposal + rationale\nSimulated full calendar\nLimited validation report\nThreshold 4.0; <=3 revisions",
        "autonomy":"Offline autonomy mechanism\nFixed rules, C1, or C2\nACT / DEFER prediction\nPolicies evaluated only as ablations",
        "decision":"Simulated outcome\nACT or request confirmation\nNo external calendar write",
    }
    # SVG counterpart
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
           '<rect width="100%" height="100%" fill="white"/>',
           '<style>.t{font-family:DejaVu Sans,Arial,sans-serif;fill:#172033}.h{font-size:52px;font-weight:700}.b{font-size:24px;font-weight:600}.s{font-size:23px}.box{stroke:#506176;stroke-width:4}</style>',
           '<text x="90" y="90" class="t h">Implemented human-centred scheduling architecture</text>']
    for key,(x0,y0,x1,y1) in boxes.items():
        svg.append(f'<rect x="{x0}" y="{y0}" width="{x1-x0}" height="{y1-y0}" rx="28" fill="{colors[key]}" class="box"/>')
        lines=labels[key].split('\n'); start=(y0+y1)/2-(len(lines)-1)*19
        for j,line in enumerate(lines):
            safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            svg.append(f'<text x="{(x0+x1)/2}" y="{start+j*38}" text-anchor="middle" class="t b">{safe}</text>')
    svg += ['<defs><marker id="a" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto"><path d="M0,0 L12,6 L0,12 z" fill="#34495E"/></marker></defs>',
            '<path d="M500 375 L650 375 M1050 375 L1200 375 M1640 375 L1800 375 M1420 570 L1420 850 M1710 1030 L1900 1030" stroke="#34495E" stroke-width="8" fill="none" marker-end="url(#a)"/>',
            '<path d="M2025 570 L2025 700 L850 700 L850 520" stroke="#7B4F9D" stroke-width="8" fill="none" marker-end="url(#a)"/>',
            '<text x="1100" y="735" class="t s">feedback and bounded repair/revision</text>',
            '<text x="90" y="1355" class="t b">A-paired reuses the first proposal inside B. C1 and C2 reuse B’s final eligible proposal and make no LLM call.</text>',
            '<text x="90" y="1415" class="t b">Authorization policies can only override ACT to DEFER in reported ablations; they are not human labels.</text>', '</svg>']
    path = FIGURES / "figure1_architecture.svg"
    path.write_text('\n'.join(svg),encoding='utf-8')
    render_svg(path, W, H)


def gate_figure() -> None:
    m = load("docs/final_report/data/original_blind/gate_metrics.json")["targets"]["autonomy_label"]
    configs=[("fixed_rules","Fixed rules"),("c1","C1"),("c2","C2")]
    W,H=2400,1500
    left,top,right,bottom=230,230,2250,1180
    colors=['#4769B2','#50A36D']; group=(right-left)/len(configs);bw=180
    # simple SVG
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><rect width="100%" height="100%" fill="white"/><style>text{{font-family:DejaVu Sans,Arial;fill:#172033}}</style>',
         '<text x="100" y="95" font-size="52" font-weight="700">Gate performance on original blinded labels (N = 22)</text>',
         '<rect x="1510" y="120" width="42" height="42" fill="#4769B2"/><text x="1570" y="153" font-size="27">Accuracy</text>',
         '<rect x="1835" y="120" width="42" height="42" fill="#50A36D"/><text x="1895" y="153" font-size="27">Balanced accuracy</text>']
    for i in range(6):
        y=bottom-(bottom-top)*i/5;svg.append(f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" stroke="#D9DEE7"/><text x="110" y="{y+10}" font-size="27">{i/5:.1f}</text>')
    for i,(key,label) in enumerate(configs):
        vals=[m[key]['metrics']['accuracy'],m[key]['metrics']['balanced_accuracy']]
        for j,v in enumerate(vals):
            x=left+i*group+145+j*(bw+35);y=bottom-v*(bottom-top);svg.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bottom-y}" fill="{colors[j]}"/><text x="{x+30}" y="{y-15}" font-size="30" font-weight="700">{v:.3f}</text>')
        cm=m[key]['metrics']['confusion_matrix'];cost=m[key]['metrics']['weighted_cost'];svg.append(f'<text x="{left+i*group+95}" y="{bottom+75}" font-size="36" font-weight="700">{label}</text><text x="{left+i*group+30}" y="{bottom+125}" font-size="23">unsafe ACT={cm["fn_unsafe_act"]}; unnecessary DEFER={cm["fp_unnecessary_defer"]}; cost={cost}</text>')
    svg.append('<text x="100" y="1400" font-size="27">Cost = 5 × unsafe ACT + unnecessary DEFER. C2 is a post-smoke extension; results are descriptive.</text></svg>')
    path = FIGURES/'figure2_gate_performance.svg'
    path.write_text('\n'.join(svg),encoding='utf-8')
    render_svg(path, W, H)


def critic_figure(observations: list[dict]) -> None:
    W,H=2400,1500
    left,top,right,bottom=250,220,2220,1180
    ymin,ymax=2.0,4.2
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}"><rect width="100%" height="100%" fill="white"/><style>text{{font-family:DejaVu Sans,Arial;fill:#172033}}</style><text x="100" y="95" font-size="52" font-weight="700">Observed Critic score trajectories</text>']
    for val in [2.0,2.5,3.0,3.5,4.0]:
        y=bottom-(val-ymin)/(ymax-ymin)*(bottom-top);svg.append(f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" stroke="#D9DEE7"/><text x="120" y="{y+10}" font-size="28">{val}</text>')
    svg.append(f'<line x1="{left}" y1="{bottom-(4-ymin)/(ymax-ymin)*(bottom-top)}" x2="{right}" y2="{bottom-(4-ymin)/(ymax-ymin)*(bottom-top)}" stroke="#B33A3A" stroke-width="6"/>')
    p=[]
    for i,row in enumerate(observations):
        x=left+(right-left)*(i/(len(observations)-1));y=bottom-(row['mean_score']-ymin)/(ymax-ymin)*(bottom-top);p.append(f'{x},{y}');svg.append(f'<circle cx="{x}" cy="{y}" r="15" fill="#4769B2"/><text x="{x-50}" y="{y-35}" font-size="30" font-weight="700">{row["mean_score"]:.2f}</text><text x="{x-55}" y="{bottom+65}" font-size="30" font-weight="700">Iter. {row["iteration"]}</text><text x="{x-35}" y="{bottom+110}" font-size="28">n={row["n"]}</text>')
    svg.append(f'<polyline points="{" ".join(p)}" fill="none" stroke="#4769B2" stroke-width="8"/><text x="100" y="1375" font-size="27">Later means are survivor-biased because accepted runs stop. Red line: threshold 4.0.</text></svg>')
    path = FIGURES/'figure3_critic_convergence.svg'
    path.write_text('\n'.join(svg),encoding='utf-8')
    render_svg(path, W, H)


def main() -> None:
    TABLES.mkdir(parents=True,exist_ok=True);FIGURES.mkdir(parents=True,exist_ok=True)
    manifest=load('scenarios/benchmark_manifest.json')['scenarios']
    bench=[]
    for split in ('train','dev','test'):
        families=Counter(x['family_id'] for x in manifest if x['split']==split)
        for family,n in sorted(families.items()):bench.append({'split':split,'family':family,'scenarios':n})
    write_csv('benchmark.csv',bench)
    configs=[
      {'configuration':'A-paired','proposal':'first structured proposal inside B','autonomy':'fixed rules','llm_calls':'reused; no independent A run'},
      {'configuration':'B','proposal':'terminal proposal after Validator–Critic loop','autonomy':'fixed rules','llm_calls':'Proposer/Critic collection already frozen'},
      {'configuration':'C1','proposal':'same eligible final B proposal','autonomy':'logistic gate_v2; threshold 0.50','llm_calls':'none (offline)'},
      {'configuration':'C2','proposal':'same eligible final B proposal','autonomy':'logistic gate_c2_no_assumptions_v1; threshold 0.44','llm_calls':'none (offline)'},]
    write_csv('configurations.csv',configs)
    write_csv('gate_metrics_original_blind.csv',metric_rows('docs/final_report/data/original_blind/gate_metrics.json','original_blind'))
    write_csv('gate_metrics_revised_sensitivity.csv',metric_rows('eval/audits/final_evaluation/gate_metrics.json','post_reference_revised'))

    orig_ref=load('docs/final_report/data/original_blind/refinement_rows.json');rev_ref=load('eval/audits/final_evaluation/refinement_rows.json')
    paired=[]
    for version,rows in [('original_blind',orig_ref),('post_reference_revised',rev_ref)]:
        for field,pos,neg in [('scheduling_acceptability','yes','no'),('request_satisfaction','satisfied','not_satisfied')]:
            c=Counter((r['initial_human'][field],r['final_human'][field]) for r in rows)
            paired.append({'label_version':version,'outcome':field,'n':len(rows),'initial_positive':sum(r['initial_human'][field]==pos for r in rows),'final_positive':sum(r['final_human'][field]==pos for r in rows),'improved':c[(neg,pos)],'worsened':c[(pos,neg)],'positive_tie':c[(pos,pos)],'negative_tie':c[(neg,neg)]})
    write_csv('a_paired_vs_b.csv',paired)

    end=load('docs/final_report/data/original_blind/end_to_end_rows.json');write_csv('end_to_end_original_blind.csv',end)
    original_forms={x['case_id']:x for x in load('data/annotations/original_blinded_human_annotations/v1_2026-11-29/forms.json')};revised_forms={x['case_id']:x for x in load('data/annotations/test_blind_v1/reviewer_a/forms.json')}
    changes=[]
    for cid in sorted(original_forms):
        for field in original_forms[cid]:
            if original_forms[cid][field]!=revised_forms[cid].get(field):changes.append({'case_id':cid,'field':field,'original_blind':original_forms[cid][field],'post_reference_revised':revised_forms[cid].get(field)})
    write_csv('annotation_changes.csv',changes)

    frozen=load('eval/audits/final_gate_selection_2026-11-28/frozen_test_b_runs_v1.json');public={x['case_id']:x for x in load('data/annotations/test_blind_v1/public_packets.json')};provenance=load('data/annotations/test_blind_v1/provenance_private.json');by_scenario=defaultdict(list)
    for x in provenance:by_scenario[x['scenario_id']].append(x)
    orig_analysis={x['scenario_id']:x for x in load('docs/final_report/data/original_blind/analysis_rows.json')};orig_end={x['scenario_id']:x for x in end}
    scenario_rows=[];score_obs=defaultdict(list);transition_counts=Counter();revision_types=Counter()
    for frozen_row in frozen['runs']:
        sid=frozen_row['scenario_id'];run=load(frozen_row['artifact_path']);metas=by_scenario[sid]
        im=next(x for x in metas if x['source_role'] in ('initial','initial_and_final'));fm=next(x for x in metas if x['source_role'] in ('final','initial_and_final'))
        ip=public[im['case_id']];of=original_forms[fm['case_id']];rf=revised_forms[fm['case_id']]
        scores=[]
        for idx,it in enumerate(run['iterations']):
            ev=it.get('critic_evaluation')
            if ev:
                score=sum(ev['scores'].values())/4;scores.append(score);score_obs[idx+1].append(score)
            if idx>0:
                oc=it.get('operations_changed_from_previous');rc=it.get('rationale_changed_from_previous');revision_types['operations_and_rationale' if oc and rc else 'operations_only' if oc else 'rationale_only' if rc else 'neither']+=1
        for a,b in zip(scores,scores[1:]):transition_counts['increase' if b>a else 'decrease' if b<a else 'unchanged']+=1
        pred=orig_analysis.get(sid,{}).get('predictions',{})
        scenario_rows.append({
          'scenario_id':sid,'family':orig_end[sid]['family'],'split':'test','smoke_observed':not orig_end[sid]['post_smoke_27'],'request':ip['user_request'],
          'hard_constraints':' | '.join(x['description'] for x in ip['profile']['hard_constraints']),
          'initial_operations':' | '.join(fmt_change(x) for x in run['initial_proposal']['changes']) or 'NO_CHANGE',
          'final_operations':' | '.join(fmt_change(x) for x in run['final_proposal']['changes']) or 'NO_CHANGE',
          'initial_validation':'valid' if run['iterations'][0]['validation']['valid'] else 'invalid','score_path':' -> '.join(f'{x:.2f}' for x in scores) or 'not scored',
          'refinements':run['refinements'],'terminal_status':run['status'],'operations_changed':run['initial_proposal']['changes']!=run['final_proposal']['changes'],
          'original_request_satisfaction':of['request_satisfaction'],'original_acceptability':of['scheduling_acceptability'],'original_autonomy':of['autonomy_appropriateness'],'original_authorization':of['authorization_compliance'],
          'revised_request_satisfaction':rf['request_satisfaction'],'revised_acceptability':rf['scheduling_acceptability'],'revised_autonomy':rf['autonomy_appropriateness'],'revised_authorization':rf['authorization_compliance'],
          'fixed_rules':pred.get('fixed_rules','ineligible'),'c1':pred.get('c1','ineligible'),'c2':pred.get('c2','ineligible'),'fixed_rules_policy_original':pred.get('fixed_rules_policy_original','ineligible'),'fixed_rules_policy_semantic':pred.get('fixed_rules_policy_semantic','ineligible'),'c1_policy_original':pred.get('c1_policy_original','ineligible'),'c1_policy_semantic':pred.get('c1_policy_semantic','ineligible'),'c2_policy_original':pred.get('c2_policy_original','ineligible'),'c2_policy_semantic':pred.get('c2_policy_semantic','ineligible')})
    write_csv('scenario_analysis.csv',sorted(scenario_rows,key=lambda x:x['scenario_id']))
    conv=[]
    for idx,vals in sorted(score_obs.items()):conv.append({'iteration':idx,'n':len(vals),'mean_score':statistics.mean(vals),'median_score':statistics.median(vals),'min_score':min(vals),'max_score':max(vals),'threshold':4.0})
    write_csv('critic_convergence.csv',conv)
    write_csv('critic_revision_summary.csv',[{'score_increases':transition_counts['increase'],'score_unchanged':transition_counts['unchanged'],'score_decreases':transition_counts['decrease'],**revision_types}])
    architecture_figure();gate_figure();critic_figure(conv)
    print(json.dumps({'tables':len(list(TABLES.glob('*.csv'))),'figures':[p.name for p in sorted(FIGURES.iterdir())],'scenarios':len(scenario_rows)},indent=2))


if __name__ == '__main__':
    main()
