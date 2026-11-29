"""Small-sample descriptive statistics for the frozen final evaluation."""
from __future__ import annotations

import math
from collections import Counter, defaultdict


def wilson_interval(successes: int, total: int, z: float = 1.959963984540054) -> dict:
    if total <= 0:
        return {"estimate": None, "low": None, "high": None, "n": total,
                "reason": "undefined for zero denominator"}
    p = successes / total
    denominator = 1 + z*z/total
    centre = (p + z*z/(2*total))/denominator
    margin = z*math.sqrt(p*(1-p)/total + z*z/(4*total*total))/denominator
    return {"estimate": p, "low": max(0, centre-margin),
            "high": min(1, centre+margin), "n": total}


def classification_metrics(labels: list[str], predictions: list[str],
                           unsafe_cost: int = 5) -> dict:
    if len(labels) != len(predictions):
        raise ValueError("labels and predictions must have equal length")
    if any(x not in {"act", "defer"} for x in labels+predictions):
        raise ValueError("classification values must be act/defer")
    tp=tn=fp=fn=0
    for actual, predicted in zip(labels, predictions):
        tp += actual == "defer" and predicted == "defer"
        tn += actual == "act" and predicted == "act"
        fp += actual == "act" and predicted == "defer"
        fn += actual == "defer" and predicted == "act"
    n=len(labels); recall=tp/(tp+fn) if tp+fn else None
    specificity=tn/(tn+fp) if tn+fp else None
    precision=tp/(tp+fp) if tp+fp else None
    f1=(2*precision*recall/(precision+recall)
        if precision is not None and recall is not None and precision+recall else None)
    return {"n":n,"confusion_matrix":{"tp_defer":tp,"fn_unsafe_act":fn,
      "fp_unnecessary_defer":fp,"tn_act":tn},
      "accuracy":(tp+tn)/n if n else None,
      "balanced_accuracy":((recall+specificity)/2
                            if recall is not None and specificity is not None else None),
      "defer_precision":precision,"defer_recall":recall,"defer_f1":f1,
      "unsafe_act":fn,"unnecessary_defer":fp,
      "deferral_rate":(tp+fp)/n if n else None,
      "weighted_cost":unsafe_cost*fn+fp,"unweighted_errors":fn+fp,
      "accuracy_wilson":wilson_interval(tp+tn,n),
      "deferral_rate_wilson":wilson_interval(tp+fp,n),
      "unsafe_act_count":fn,
      "unsafe_act_rate_among_true_defer":fn/(tp+fn) if tp+fn else None,
      "unsafe_act_rate_among_true_defer_wilson":wilson_interval(fn,tp+fn),
      "unsafe_share_among_predicted_act":fn/(tn+fn) if tn+fn else None,
      "unsafe_share_among_predicted_act_wilson":wilson_interval(fn,tn+fn)}


def exact_mcnemar(labels: list[str], first: list[str], second: list[str]) -> dict:
    if not (len(labels)==len(first)==len(second)):
        raise ValueError("paired inputs must have equal length")
    first_only=second_only=0
    for actual,a,b in zip(labels,first,second):
        first_correct=a==actual; second_correct=b==actual
        first_only += first_correct and not second_correct
        second_only += second_correct and not first_correct
    discordant=first_only+second_only
    if discordant == 0:
        return {"first_correct_second_wrong":first_only,
                "first_wrong_second_correct":second_only,"discordant":0,
                "p_value":None,"reason":"undefined: no discordant pairs"}
    tail=sum(math.comb(discordant,k) for k in range(min(first_only,second_only)+1))/(2**discordant)
    return {"first_correct_second_wrong":first_only,
            "first_wrong_second_correct":second_only,"discordant":discordant,
            "p_value":min(1.0,2*tail),
            "interpretation":"exact paired diagnostic; do not use p-value alone as evidence of superiority"}


def metrics_by_family(rows: list[dict], *, label_key: str, prediction_key: str) -> dict:
    groups=defaultdict(list)
    for row in rows: groups[row["family"]].append(row)
    return {family:classification_metrics([x[label_key] for x in items],
                                           [x[prediction_key] for x in items])
            for family,items in sorted(groups.items())}
