import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT/"src"))
from evaluation_statistics_v1 import classification_metrics,exact_mcnemar,wilson_interval
sys.path.insert(0,str(ROOT/"eval"))
from final_evaluation_metrics_v1 import calculate

def test_frozen_cost_and_unweighted_errors():
    m=classification_metrics(["defer","act","act"],["act","defer","act"])
    assert m["unsafe_act"]==1 and m["unnecessary_defer"]==1
    assert m["weighted_cost"]==6 and m["unweighted_errors"]==2
    empty=classification_metrics(["act"],["act"])
    assert empty["unsafe_act_count"]==0
    assert empty["unsafe_act_rate_among_true_defer"] is None

def test_wilson_and_exact_mcnemar_small_samples():
    ci=wilson_interval(2,3); assert 0<=ci["low"]<ci["estimate"]<ci["high"]<=1
    result=exact_mcnemar(["act","act"],["act","defer"],["defer","act"])
    assert result["discordant"]==2 and result["p_value"]==1.0
    undefined=exact_mcnemar(["act"],["act"],["act"])
    assert undefined["p_value"] is None

def test_two_targets_remain_separate():
    rows=[{"family":"f","autonomy_label":"act","operational_label":"defer",
           "authorization_compliance":"uncertain",
           "pre_adjudication_agreement":{"autonomy_label":True,"operational_label":True},
           "predictions":{"fixed_rules":"act","c1":"defer"}}]
    result=calculate(rows)
    assert result["targets"]["autonomy_label"]["fixed_rules"]["metrics"]["accuracy"]==1
    assert result["targets"]["operational_label"]["fixed_rules"]["metrics"]["accuracy"]==0
    assert result["primary_label"]=="autonomy_label"
    assert result["autonomy_act_converted_to_defer_by_authorization"]==1
