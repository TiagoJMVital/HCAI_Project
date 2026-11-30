"""Verify frozen hashes of a prepared annotation package without reading labels."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/"src"))
from frozen_test_b_v1 import MANIFEST_PATH,load_and_verify
from test_annotation_v1 import file_sha256


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base",type=Path,default=ROOT/"data/annotations/test_blind_v1")
    a=p.parse_args();m=json.loads((a.base/"package_manifest.json").read_text())
    checks={
      "approved_freeze_sha256":ROOT/"eval/audits/final_gate_selection_2026-11-28/FINAL_EXPERIMENT_FREEZE_RECORD.json",
      "public_packets_sha256":a.base/"public_packets.json",
      "private_provenance_sha256":a.base/"provenance_private.json",
      "rubric_sha256":ROOT/"docs/FINAL_HUMAN_EVALUATION_RUBRIC.md",
      "review_schema_sha256":ROOT/"schemas/test_human_review_v1.schema.json",
      "finalization_schema_sha256":ROOT/"schemas/single_reviewer_finalization_v1.schema.json",
      "frozen_b_manifest_sha256":ROOT/MANIFEST_PATH,
    }
    errors=[name for name,path in checks.items() if m.get(name)!=file_sha256(path)]
    order=a.base/"reviewer_a/order.json"
    if m.get("reviewer_order_sha256",{}).get("reviewer_a")!=file_sha256(order):errors.append("reviewer_order_sha256.reviewer_a")
    runtime=m.get("interface_runtime",{})
    runtime_checks={"test_annotation_app_sha256":ROOT/"test_annotation_app.py",
                    "shared_annotation_app_sha256":ROOT/"annotation_app.py",
                    "annotation_v2_ui_sha256":ROOT/"src/annotation_v2_ui.py",
                    "calendar_view_sha256":ROOT/"src/calendar_view.py"}
    for name,path in runtime_checks.items():
        if runtime.get(name)!=file_sha256(path):errors.append(f"interface_runtime.{name}")
    amendment=ROOT/runtime.get("post_freeze_amendment","")
    if (not amendment.is_file() or runtime.get("post_freeze_amendment_sha256")
            != file_sha256(amendment)):errors.append("interface_runtime.post_freeze_amendment_sha256")
    alignment=ROOT/runtime.get("annotation_ui_alignment","")
    if (not alignment.is_file() or runtime.get("annotation_ui_alignment_sha256")
            != file_sha256(alignment)):errors.append("interface_runtime.annotation_ui_alignment_sha256")
    load_and_verify(ROOT)
    if errors:raise ValueError(f"annotation package hash mismatch: {errors}")
    print(json.dumps({"package_manifest_sha256":file_sha256(a.base/"package_manifest.json"),"verified_files":len(checks)+len(runtime_checks)+3,"errors":[]},indent=2))
if __name__=="__main__":main()
