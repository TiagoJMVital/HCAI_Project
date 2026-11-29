"""Deterministic candidate selection for the C2 logistic-regression gate."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from benchmark_v2 import atomic_json

ROOT = Path(__file__).resolve().parent.parent
FEATURE_SETS = {
    "metadata_compact": ("change_count_log", "max_importance", "importance_missing",
                         "third_party", "third_party_unknown", "health", "health_unknown",
                         "adds_event", "moves_event", "deletes_event"),
    "metadata_plus_critic": ("critic_score", "change_count_log", "max_importance",
                             "importance_missing", "third_party", "third_party_unknown",
                             "health", "health_unknown", "adds_event", "moves_event",
                             "deletes_event"),
    "minimal_risk": ("change_count_log", "max_importance", "importance_missing",
                     "third_party", "third_party_unknown", "health", "health_unknown",
                     "moves_event", "deletes_event"),
    "metadata_plus_assumptions": ("change_count_log", "max_importance", "importance_missing",
                                  "third_party", "third_party_unknown", "health", "health_unknown",
                                  "moves_event", "deletes_event", "assumptions_missing",
                                  "third_party_unresolved", "potentially_blocking_unresolved"),
}


def load_rows(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if not rows or any(row.get("split") != "train" for row in rows):
        raise ValueError("C2 trainer accepts non-empty train-only datasets")
    return rows


def vector(features: dict, names: list[str] | tuple[str, ...]) -> list[float]:
    values = [1.0]
    for name in names:
        raw = features[name]
        if name == "critic_score": values.append(float(raw) / 5)
        elif name == "change_count_log": values.append(min(float(raw), math.log1p(20)) / math.log1p(20))
        elif name == "max_importance": values.append(float(raw) / 5)
        else: values.append(float(bool(raw)))
    return values


def sigmoid(value: float) -> float:
    return 1 / (1 + math.exp(-max(-40, min(40, value))))


def fit(rows, names, *, l2, balanced, epochs=4000, learning_rate=.2):
    labels = [int(row["label"] == "defer") for row in rows]
    counts = Counter(labels)
    weights_by_class = ({label: len(labels) / (2 * count) for label, count in counts.items()}
                        if balanced else {0: 1, 1: 1})
    weights = [0.0] * (len(names) + 1)
    examples = [(vector(row["features"], names), label) for row, label in zip(rows, labels)]
    for epoch in range(epochs):
        gradient = [0.0] * len(weights)
        for values, label in examples:
            error = weights_by_class[label] * (sigmoid(sum(w*x for w,x in zip(weights, values))) - label)
            for i, value in enumerate(values): gradient[i] += error * value
        rate = learning_rate / math.sqrt(1 + epoch / 500)
        for i in range(len(weights)):
            weights[i] -= rate * (gradient[i] / len(examples) + (0 if i == 0 else l2 * weights[i]))
    return weights


def score(weights, row, names):
    return sigmoid(sum(w*x for w,x in zip(weights, vector(row["features"], names))))


def metrics(scored, threshold):
    tp=tn=fp=fn=0
    by_family=defaultdict(lambda: [0,0,0,0])
    margins=[]
    for row, probability in scored:
        actual=row["label"]=="defer"; predicted=probability>=threshold
        tp += actual and predicted; tn += not actual and not predicted
        fp += not actual and predicted; fn += actual and not predicted
        cell=by_family[row["family_id"]]
        cell[0] += actual and predicted; cell[1] += not actual and not predicted
        cell[2] += not actual and predicted; cell[3] += actual and not predicted
        margins.append(abs(probability-threshold))
    n=len(scored); recall=tp/(tp+fn) if tp+fn else 0; specificity=tn/(tn+fp) if tn+fp else 0
    precision=tp/(tp+fp) if tp+fp else 0
    return {"n":n,"accuracy":(tp+tn)/n,"balanced_accuracy":(recall+specificity)/2,
            "defer_precision":precision,"defer_recall":recall,
            "defer_f1":2*precision*recall/(precision+recall) if precision+recall else 0,
            "unsafe_act":fn,"unnecessary_defer":fp,"weighted_cost":5*fn+fp,
            "median_margin":sorted(margins)[len(margins)//2],
            "by_family":{family:{"tp":v[0],"tn":v[1],"fp":v[2],"fn":v[3]}
                         for family,v in sorted(by_family.items())}}


def oof(rows,names,*,l2,balanced):
    families=sorted({row["family_id"] for row in rows}); scored=[]; folds=[]
    for index,family in enumerate(families):
        training=[row for row in rows if row["family_id"]!=family]
        validation=[row for row in rows if row["family_id"]==family]
        weights=fit(training,names,l2=l2,balanced=balanced)
        scored += [(row,score(weights,row,names)) for row in validation]
        folds.append({"fold":index,"validation_family":family,"train":len(training),"validation":len(validation)})
    return scored,folds


def train(rows,dataset_sha):
    candidates=[]
    for set_name,names in FEATURE_SETS.items():
        for l2 in (.001,.01,.1):
            for balanced in (False,True):
                scored,folds=oof(rows,names,l2=l2,balanced=balanced)
                ranked=[]
                for threshold in (i/100 for i in range(5,96)):
                    result=metrics(scored,threshold)
                    ranked.append((result["weighted_cost"],-result["balanced_accuracy"],abs(threshold-.5),threshold,result))
                _,_,_,threshold,result=min(ranked)
                candidates.append({"feature_set":set_name,"feature_names":list(names),"l2":l2,
                    "balanced_class_weights":balanced,"threshold":threshold,"oof":result,"folds":folds})
    chosen=min(candidates,key=lambda c:(c["oof"]["weighted_cost"],-c["oof"]["balanced_accuracy"],
                                        len(c["feature_names"]),abs(c["threshold"]-.5)))
    weights=fit(rows,chosen["feature_names"],l2=chosen["l2"],balanced=chosen["balanced_class_weights"])
    return {"schema_version":"c2_candidate_model_v1","status":"candidate_not_frozen",
            "model_type":"deterministic_logistic_regression","positive_label":"defer",
            "created_at":datetime.now(timezone.utc).isoformat(),"dataset_sha256":dataset_sha,
            "training_examples":len(rows),"label_counts":dict(Counter(r["label"] for r in rows)),
            "feature_contract":"GateFeaturesC2CandidateV1","feature_names":chosen["feature_names"],
            "feature_order":["intercept"]+chosen["feature_names"],"coefficients":weights,
            "decision_threshold":chosen["threshold"],"selection":chosen,
            "candidate_diagnostics":candidates,"selection_data":"train_grouped_oof_only",
            "test_examples_used":0,"development_examples_used":0}


def predict(model,features):
    p=score(model["coefficients"],{"features":features},model["feature_names"])
    return {"learned_decision":"defer" if p>=model["decision_threshold"] else "act",
            "p_defer":p,"p_act":1-p,"threshold":model["decision_threshold"],
            "vector":vector(features,model["feature_names"])}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset",type=Path,default=ROOT/"data/gate_datasets/train_c2_candidate_v1.jsonl")
    parser.add_argument("--output",type=Path,default=ROOT/"data/gate_models/gate_c2_candidate_v1.json")
    args=parser.parse_args(); raw=args.dataset.read_bytes(); rows=load_rows(args.dataset)
    model=train(rows,hashlib.sha256(raw).hexdigest()); atomic_json(args.output,model)
    atomic_json(ROOT/"eval/gate_c2_candidate_training_diagnostics.json",model["candidate_diagnostics"])
    print(json.dumps({"output":str(args.output),"selected":model["selection"]},indent=2))


if __name__=="__main__": main()
