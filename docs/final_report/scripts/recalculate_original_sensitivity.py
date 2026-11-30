#!/usr/bin/env python3
"""Rebuild final-evaluation rows and metrics with the preserved blind labels.

This script never invokes an LLM, retrains a model, derives a new Gate prediction,
or modifies frozen artefacts. It gives the existing frozen analysis builder a
temporary annotation package whose only changed input is reviewer_a/forms.json.
Outputs are written under docs/final_report/data/.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
CURRENT = ROOT / "data/annotations/test_blind_v1"
ORIGINAL = ROOT / "data/annotations/original_blinded_human_annotations/v1_2026-11-29"
OUTPUT = ROOT / "docs/final_report/data"
ANALYSIS_PYTHON = (
    ROOT / ".venv/bin/python" if (ROOT / ".venv/bin/python").exists() else Path(sys.executable)
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="hcai_original_labels_") as raw_tmp:
        base = Path(raw_tmp)
        (base / "reviewer_a").mkdir()
        shutil.copy2(ORIGINAL / "forms.json", base / "reviewer_a/forms.json")
        shutil.copy2(ORIGINAL / "provenance_private.json", base / "provenance_private.json")
        shutil.copy2(ORIGINAL / "package_manifest.json", base / "package_manifest.json")

        finalization = json.loads((CURRENT / "human_review_finalization.json").read_text())
        finalization["label_source"] = (
            "preserved original blinded reviewer_a judgments; reconstructed offline "
            "for sensitivity analysis"
        )
        finalization["source_hashes"]["reviewer_a_forms_sha256"] = sha256(
            base / "reviewer_a/forms.json"
        )
        (base / "human_review_finalization.json").write_text(
            json.dumps(finalization, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        subprocess.run(
            [
                str(ANALYSIS_PYTHON),
                str(ROOT / "eval/build_final_analysis_rows_v1.py"),
                "--base",
                str(base),
                "--output-dir",
                str(OUTPUT / "original_blind"),
            ],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            [
                str(ANALYSIS_PYTHON),
                str(ROOT / "eval/final_evaluation_metrics_v1.py"),
                "--input",
                str(OUTPUT / "original_blind/analysis_rows.json"),
                "--output",
                str(OUTPUT / "original_blind/gate_metrics.json"),
            ],
            cwd=ROOT,
            check=True,
        )

    provenance = {
        "analysis": "original blinded labels used as primary sensitivity source",
        "original_forms_sha256": sha256(ORIGINAL / "forms.json"),
        "revised_forms_sha256": sha256(CURRENT / "reviewer_a/forms.json"),
        "frozen_gate_metrics_sha256": sha256(
            ROOT / "eval/audits/final_evaluation/gate_metrics.json"
        ),
        "original_analysis_rows_sha256": sha256(
            OUTPUT / "original_blind/analysis_rows.json"
        ),
        "original_gate_metrics_sha256": sha256(
            OUTPUT / "original_blind/gate_metrics.json"
        ),
        "invariants": [
            "same frozen B proposals and result calendars",
            "same persisted C1/C2 predictions",
            "same fixed-rule and policy implementations",
            "same thresholds and eligibility code",
            "no LLM call and no model training",
        ],
    }
    (OUTPUT / "original_blind/PROVENANCE.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(provenance, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
