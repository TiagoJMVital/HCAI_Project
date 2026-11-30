# HCAI Calendar Assistant

A research prototype for studying human-centred autonomy in calendar rescheduling. The system combines a structured Proposer, deterministic Validator, independent Critic, fixed autonomy rules, and learned gates that decide whether a technically accepted proposal should be acted on or deferred to a person. All calendars are synthetic and every ACT result is a simulated recommendation: the project has no external calendar write integration.

## Quick Start

```bash
git clone <repository-url>
cd HCAI_Project
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run evaluation_app.py
```

The **Evaluation Results** tab loads all 30 frozen evaluation scenarios offline. IAedu credentials are not required. The separate development annotation interface remains available as `annotation_app.py`, but it is not the delivery interface.

## Project overview

The project investigates when an AI calendar assistant should propose, revise, act, or defer. It evaluates technical validity, proposal quality, autonomy appropriateness, and authorization compliance while keeping the person in control of consequential or uncertain changes. The completed experimental analysis is in [`docs/final_report/`](docs/final_report/).

## Architecture

![HCAI architecture](docs/final_report/figures/figure1_architecture.svg)

- **Proposer:** produces typed calendar operations and a structured rationale.
- **Validator V1:** deterministically checks the frozen technical rules.
- **Critic:** reviews the resulting calendar and may request up to three revisions under the frozen acceptance policy.
- **B — Fixed rules:** applies fixed autonomy rules to the final Critic-accepted proposal.
- **A-paired:** applies those rules to B's first proposal; it is derived offline, not an independent agent run.
- **C1:** the original frozen learned Learning-to-Defer gate.
- **C2:** the final `gate_c2_no_assumptions_v1.json` experimental extension.
- **Authorization Policies:** original and semantic policy ablations, reported separately from mandatory gate decisions.

## Repository structure

```text
evaluation_app.py                 Final professor-facing Streamlit interface
run_demo.py                       Single-command post-evaluation runner/importer
src/                              Frozen architecture and presentation helpers
schemas/                          Structured data contracts
scenarios/train/                  60 official training scenarios, by family
scenarios/evaluation/             30 official evaluation scenarios, by family
scenarios/development/            10 development scenarios, by family
data/gate_models/                 Frozen C1 and final C2 models
data/gate_datasets/               Gate training datasets
data/annotations/                 Original and revised assessment artefacts
data/scenario_sidecars/           SHA-bound scientific sidecars
eval/runs/avaliacao/teste/        Frozen official A-paired/B/C1/C2 results
eval/runs/demo/                   Local New Experiments (ignored by Git)
eval/audits/                      Freeze records, manifests, and audits
docs/final_report/                Report, official tables, figures, and data
tests/                            Offline technical and integrity tests
```

Historical paths remain in the original freeze artefacts. [`data/manifest_migrations/scenario_layout_final_delivery_v1.json`](data/manifest_migrations/scenario_layout_final_delivery_v1.json) records every old/new scenario path and identical SHA-256 before and after migration.

## Installation

The delivery was tested with the repository environment on Python 3.14; the code and dependency ranges target Python 3.12 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`.

## Explore the official evaluation

```bash
streamlit run evaluation_app.py
```

The interface provides the official summary, context, synchronized calendars, actual iterations, Validator and Critic outcomes, terminal state, A-paired/B/C1/C2 comparison, policy ablations, and read-only original/revised assessments. It reads persisted artefacts only and works without `.env`.

## Run a new experiment

New generation requires the professor's own IAedu credentials:

```bash
cp .env.example .env
```

Set the required `IAEDU_*` values, then list the 10 development and 30 evaluation scenarios available for professor-run experiments:

```bash
python run_demo.py --list-scenarios
python run_demo.py --scenario-id pm_overwhelmed_thursday_focus_time_004
```

The command validates the scenario, runs frozen B, persists each iteration, derives A-paired, C1 and final C2 offline, calculates authorization ablations, and publishes only a complete run under `eval/runs/demo/`. Refresh **New Experiments** in the open app; no restart or manual import is required.

Recovery and inspection:

```bash
python run_demo.py --scenario-id pm_overwhelmed_thursday_focus_time_004 --dry-run
python run_demo.py --scenario-id <scenario_id> --resume <checkpoint.json>
python run_demo.py --import-b <completed-B-result.json>
```

A Validator or Critic rejection is a valid terminal result and remains viewable. Authentication, quota, communication, invalid provider response, and interruption errors are technical failures, so incomplete runs are not imported. Offline work can be retried with `--import-b` without repeating completed IAedu calls.

## Experimental configurations

| Configuration | Proposal | Autonomy mechanism |
| --- | --- | --- |
| A-paired | First proposal from B | Frozen fixed rules |
| B | Final Critic-reviewed proposal | Frozen fixed rules |
| C1 | Same eligible final B proposal | Original learned gate |
| C2 | Same eligible final B proposal | Final improved learned gate |

C2 is an experimental extension. Authorization Policies are ablations, not required components of C1 or C2. Ineligible proposals do not receive fabricated gate decisions.

## Reproducibility

- Official runs: `eval/runs/avaliacao/teste/`
- Frozen inventory and records: `eval/audits/final_gate_selection_2026-11-28/`
- Primary and revised annotations: `data/annotations/`
- Official metrics: `docs/final_report/data/original_blind/`
- Models and datasets: `data/gate_models/`, `data/gate_datasets/`
- Offline derivation and analysis: `eval/`

Offline reproduction needs no provider. New experiments are separate post-evaluation activity and require IAedu.

```bash
python src/benchmark_v2.py validate
python -m pytest -q
```

## Limitations

- Calendars are synthetic and the evaluation covers three families.
- ACT is simulated; no external calendar is changed.
- New proposal generation depends on IAedu and user-supplied credentials.
- DEFER and policy outcomes may require human confirmation or clarification.
- One evaluator completed the final human assessment; the revision is sensitivity analysis, not a second independent blind review.
- The small experimental sample does not establish deployment safety or broad generalization.

See [`docs/FINAL_DELIVERY_READINESS.md`](docs/FINAL_DELIVERY_READINESS.md) for the delivery verification record.
