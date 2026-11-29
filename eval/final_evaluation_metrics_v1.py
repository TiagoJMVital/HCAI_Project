"""Generate frozen autonomy/operational metrics from single-reviewer analysis rows.

Expected input is a JSON array. Each row has ``family``, optional
``autonomy_label``/``operational_label`` and a ``predictions`` mapping. Rows
without an applicable human label or prediction are excluded with counts.
"""
from __future__ import annotations
import argparse,json,sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT/"src"))
from evaluation_statistics_v1 import classification_metrics,exact_mcnemar,metrics_by_family
from test_annotation_v1 import atomic_write

PRESPECIFIED_PAIRS=(
  ("fixed_rules","c1"),("c1","c2"),
  ("fixed_rules_policy_original","c1_policy_original"),
  ("fixed_rules_policy_semantic","c1_policy_semantic"),
  ("fixed_rules_policy_original","c2_policy_original"),
  ("fixed_rules_policy_semantic","c2_policy_semantic"),
)

def calculate(rows):
    configs=sorted({name for row in rows for name in row.get("predictions",{})})
    authorization=Counter(row.get("authorization_compliance") for row in rows
                          if row.get("authorization_compliance") in {"authorized","not_authorized","uncertain"})
    converted=sum(row.get("autonomy_label")=="act" and row.get("operational_label")=="defer"
                  and row.get("authorization_compliance") in {"not_authorized","uncertain"} for row in rows)
    output={"primary_label":"autonomy_label","secondary_label":"operational_label",
      "authorization_counts":dict(authorization),
      "autonomy_act_converted_to_defer_by_authorization":converted,
      "targets":{},"paired_comparisons":{},"limitations":[
      "descriptive small-sample analysis; three families may induce within-family dependence",
      "single human reviewer; no inter-rater agreement, adjudication or agreement-only sensitivity analysis",
      "p-values are paired diagnostics and never standalone evidence of superiority"]}
    for target in ("autonomy_label","operational_label"):
        output["targets"][target]={}
        for config in configs:
            eligible=[{"family":row["family"],"label":row.get(target),
                       "prediction":row.get("predictions",{}).get(config)} for row in rows
                      if row.get(target) in {"act","defer"}
                      and row.get("predictions",{}).get(config) in {"act","defer"}]
            output["targets"][target][config]={
              "metrics":classification_metrics([x["label"] for x in eligible],
                                                [x["prediction"] for x in eligible]),
              "by_family":metrics_by_family(eligible,label_key="label",prediction_key="prediction"),
              "excluded":len(rows)-len(eligible)}
        for first,second in PRESPECIFIED_PAIRS:
            paired=[row for row in rows if row.get(target) in {"act","defer"}
                    and row.get("predictions",{}).get(first) in {"act","defer"}
                    and row.get("predictions",{}).get(second) in {"act","defer"}
                    and (not (first=="c1" and second=="c2")
                         or row.get("post_smoke_27") is True)]
            if first in configs and second in configs:
                output["paired_comparisons"][f"{target}:{first}_vs_{second}"]=exact_mcnemar(
                  [x[target] for x in paired],[x["predictions"][first] for x in paired],
                  [x["predictions"][second] for x in paired]) | {"n":len(paired),
                  "subset":"post_smoke_27" if (first,second)==("c1","c2") else "all_jointly_eligible"}
    return output

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--input",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    result=calculate(json.loads(a.input.read_text()));atomic_write(a.output,result);print(a.output)
if __name__=="__main__":main()
