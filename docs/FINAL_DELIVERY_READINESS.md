# Final Delivery Readiness

## 1. Final repository structure

The delivery separates architecture code (`src/`), schemas, the 60 training scenarios (`scenarios/train/`), the 10 development scenarios (`scenarios/development/`), the 30 official evaluation scenarios (`scenarios/evaluation/`), frozen models/datasets, official runs, annotations, documentation, and tests. Post-evaluation runs are isolated under the Git-ignored `eval/runs/demo/` tree.

## 2. Interface changes

`evaluation_app.py` is the final English, read-only Streamlit interface. It reuses the existing weekly calendar renderer and comparison semantics without modifying the frozen scientific pipeline. The development annotation app remains separate.

## 3. Evaluation Results

The app discovers exactly the 30 runs in the frozen B inventory and loads their persisted A-paired, B, C1, and C2 artefacts offline. It presents the official summary, scenario context, synchronized calendars, actual refinement iterations, deterministic operation comparisons, Validator/Critic outcomes, final terminal state, autonomy decisions, policy ablations, and read-only primary/sensitivity human assessments.

## 4. New Experiments

Completed post-evaluation runs use the same presentation components but never load official human labels. Multiple runs of one scenario are distinguished by run ID and timestamp. Incomplete or integrity-invalid B artefacts are not discovered.

## 5. Execution and import command

`python run_demo.py --scenario-id <scenario_id>` performs the provider-backed B run and all offline derivations. `--list-scenarios`, `--dry-run`, `--resume <checkpoint>`, and `--import-b <completed-result>` support discovery and recovery without duplicating completed provider calls.

## 6. Scenario organization

The `scenarios/` directory contains `train/`, `development/`, and `evaluation/`, organized by family. The professor-facing runner exposes only the 10 development and 30 evaluation scenarios; the 60 training scenarios remain available for scientific reproduction but cannot be selected through `run_demo.py`. SHA-bound sidecars are under `data/scenario_sidecars/`.

## 7. Path migration

`data/manifest_migrations/scenario_layout_final_delivery_v1.json` records original path, new path, scenario ID, original split, and identical before/after SHA-256 for all 100 scenarios. Historical freeze records were not rewritten. Runtime resolution supports the new paths while continuing to authenticate content against the original readiness hashes.

## 8. Scientific preservation

No Proposer, Critic, Validator, prompt, acceptance criterion, revision limit, fixed rule, gate feature, threshold, authorization policy, training dataset, scenario content, official run, annotation, or metric was changed. C2 loading is pinned to `gate_c2_no_assumptions_v1.json`. The offline frozen-gate check verified both model/dataset hashes and all 30 B sources. No IAedu call or official scenario rerun was performed.

## 9. Test result

- `python -m pytest -q`: **224 passed, 3 skipped**.
- Streamlit AppTest: both main tabs rendered with **0 exceptions**.
- Mock/artifact import: completed B import, A-paired derivation, C1/C2 inference, ablations, discovery, and cleanup succeeded without provider calls.
- Frozen gate dry-run: 30 sources, expected terminal counts, model/dataset hashes verified, 0 LLM calls.
- Frozen A-paired dry-run: 30 verified existing artefacts, 0 LLM calls.
- `git diff --check`: passed.
- Secret scan: `.env` and demo outputs are ignored; no credential-like value was found in the working tree or reachable Git history.

## 10. Remaining limitations

No live IAedu execution was tested during delivery preparation. Provider authentication, quota, and transport handling are covered by existing mocked tests and the resumable runner contract. Dependency imports and the installed Streamlit 1.67/Python 3.14 environment were verified, but a second clean network installation was not created. Synthetic calendars, small evaluation size, simulated ACT semantics, and the single-evaluator protocol remain research limitations.

## 11. Instructions for the professor

Install dependencies and run `streamlit run evaluation_app.py` to inspect the full official evaluation offline. For a new development or evaluation run, copy `.env.example` to `.env`, add personal IAedu credentials, list IDs with `python run_demo.py --list-scenarios`, and execute one with `python run_demo.py --scenario-id <scenario_id>`. Training scenarios are intentionally excluded from this command. Refresh the New Experiments tab afterward.

## 12. Delivery status

The repository is technically ready for local professor review. Git commit and publication remain intentionally pending owner approval of the interface and final organization.
