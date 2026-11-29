import json
import sys
from pathlib import Path

import jsonschema
import pytest

ROOT=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(ROOT/"src"),str(ROOT/"eval")]
from annotation_workflow_v1 import finalize,status
from test_annotation_v1 import atomic_write,blank_review,derive_operational,file_sha256


def review(case,complete):
    row=blank_review(case,no_changes=False,technically_valid=True)
    if complete:
        row.update(status="complete",request_satisfaction="satisfied",
          scheduling_acceptability="yes",scheduling_justification=None,
          autonomy_appropriateness="act",autonomy_justification=None,
          authorization_compliance="authorized",authorization_justification=None)
        row["derived_operational_decision"]=derive_operational(row)
    return row


def fixture(base):
    cases=["s1_i","s1_f","s2_i","s2_f"]
    forms=[review(case,case.startswith("s1")) for case in cases]
    atomic_write(base/"reviewer_a/forms.json",forms)
    atomic_write(base/"provenance_private.json",[
      {"case_id":"s1_i","scenario_id":"s1","source_role":"initial"},
      {"case_id":"s1_f","scenario_id":"s1","source_role":"final"},
      {"case_id":"s2_i","scenario_id":"s2","source_role":"initial"},
      {"case_id":"s2_f","scenario_id":"s2","source_role":"final"}])
    atomic_write(base/"package_manifest.json",{"fixture":True})


def test_partial_finalization_is_explicit_and_hashes_single_reviewer(tmp_path):
    fixture(tmp_path)
    assert status(tmp_path)["complete_scenarios"]==1
    with pytest.raises(ValueError,match="full completion"):
        finalize(tmp_path,allow_partial=False,confirm_partial=False,partial_reason=None)
    with pytest.raises(ValueError,match="requires"):
        finalize(tmp_path,allow_partial=True,confirm_partial=False,partial_reason="deadline")
    target=finalize(tmp_path,allow_partial=True,confirm_partial=True,partial_reason="deadline")
    data=json.loads(target.read_text())
    assert data["mode"]=="partial" and data["complete_scenarios_private"]==["s1"]
    assert data["missing_scenarios_private"]==["s2"]
    assert data["source_hashes"]["reviewer_a_forms_sha256"]==file_sha256(tmp_path/"reviewer_a/forms.json")
    assert "reviewer_b" not in json.dumps(data)


def test_final_schemas_are_well_formed():
    for name in ("test_human_review_v1.schema.json","single_reviewer_finalization_v1.schema.json","final_evaluation_row_v1.schema.json",
                 "gate_analysis_row_v1.schema.json"):
        schema=json.loads((ROOT/"schemas"/name).read_text())
        jsonschema.Draft202012Validator.check_schema(schema)
