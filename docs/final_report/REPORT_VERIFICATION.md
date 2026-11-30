# Report Verification

## Delivery status

The article and supplement were checked against the practical-lab statement, the proposal, the final approved protocol, the frozen artefacts, and the repository code. The report is written as a complete English scientific paper, contains no TODOs or editorial notes, preserves the requested title/authors/affiliation and main-section structure, and keeps references outside the estimated page count. It does not claim a user study, measured trust, real calendar execution, or general Gate superiority.

The final article contains approximately 5,129 words including references, captions, and tables. In the IJCAI two-column format, the body is expected to occupy approximately 9–12 pages, depending on float placement and bibliography styling, and therefore remain below the 15-page limit excluding references. Exact pagination must be verified only when the Markdown is typeset with the official template; no PDF compilation toolchain was introduced into the frozen repository.

## Practical-lab requirements

| Requirement | Status | Evidence in deliverable |
|---|---|---|
| English scientific paper | Satisfied | `FINAL_PROJECT_REPORT.md` |
| Maximum 15 pages, two columns, references excluded | Satisfied by conservative estimate | 5,129 words; estimated 9–12 IJCAI pages; final typeset check noted |
| IJCAI-style organization | Satisfied structurally | Abstract; Introduction; Related Work; Materials; Approach; Evaluation; Conclusion; References |
| Relevance to HCAI | Satisfied | Explicit separation of proposal quality, autonomy, and authorization |
| Significance and novelty stated proportionally | Satisfied | Contributions limited to implemented architecture and benchmark evidence |
| Technical soundness | Satisfied | Frozen models/thresholds, paired design, eligibility and uncertainty documented |
| Clarity and reproducibility | Satisfied | Figures, source tables, row-level supplement, scripts, provenance hashes |
| Repository URL | Satisfied | GitHub URL in Introduction |
| Software artefact | Existing; not modified | Frozen implementation and experimental artefacts retained |
| No demonstration-interface implementation | Satisfied | No interface code created or changed |

## Required structure and content

| Requested element | Verification |
|---|---|
| Original title, authors, affiliation | Matches proposal: Pedro Oliveira, Tiago Vital; University of Coimbra, Department of Informatics Engineering, Portugal |
| Abstract without assumed Gate superiority | Reports C1/C2 separately and qualifies C2's post-smoke provenance |
| Introduction contributions | Scheduling/trade-offs; Validator–Critic refinement; imitation Gate; policy analysis |
| Related Work | Preserves the proposal's ten relevant sources; every reference is cited and every citation resolves |
| Materials | Actual Python/Pydantic/Streamlit/JSON implementation and IAedu GPT-5.5 stated; proposal-only n8n/Ollama/Gemma/Llama/Google Calendar excluded from the final experiment |
| Benchmark | 100 scenarios, grouped 60/10/30 split and effective supervised/annotation denominators distinguished |
| Approach | Proposer, Validator V1, Critic context boundary, C1, C2, policies, and A-paired/B/C1/C2 configuration table included |
| Human evaluation | Single reviewer; 59 deduplicated proposals; original blind primary, post-reference revised sensitivity; no kappa |
| Qualitative evaluation | Six test cases spanning hard constraints, trade-offs, ambiguity, refinement, gate contrast, failures, and NO_CHANGE |
| Quantitative evaluation | A-paired/B, Critic convergence, Gates, C1/C2, policies, end-to-end, Wilson intervals and exact paired tests |
| H1–H5 | Evidence balance integrated in paper and tabulated in supplement |
| Limitations | Small synthetic benchmark, three test families, one run/scenario, one reviewer, historical-label mismatch, C2 post-smoke, no users/calendars, limited authorization |
| No unsupported trust claim | Trust is discussed as motivation only; explicitly not measured |

## Changes from the proposal

| Proposal plan | Implemented study reported |
|---|---|
| n8n orchestration, local Ollama models and Google Calendar were considered | Final experimental runs use Python orchestration and IAedu GPT-5.5; calendars are deterministic synthetic simulations with no external write path |
| Two annotators and agreement analysis | One final reviewer in single-reviewer mode; no agreement or kappa is invented |
| Illustrative expected Gate advantage | Replaced by observed results; C1 does not improve the primary cost over fixed rules |
| Separate A and B configurations implied | A-paired reuses the first proposal inside each B run; no claim of 30 independent A runs |
| General learning-to-defer evaluation | C1 uses 43 historical examples; C2 is explicitly a post-smoke extension; effective test N is 22/19 |
| Rationale-quality evaluation anticipated | No dedicated validated rationale label was collected; report uses author inspection only |
| Proposal figures contained illustrative targets | All figures regenerated from final artefacts and labelled with real denominators |

## Metric provenance and denominators

| Claim or metric | Numerator/denominator | Primary source | Cross-check |
|---|---|---|---|
| Benchmark size/splits | 60 train + 10 dev + 30 test = 100 | `scenarios/benchmark_manifest.json` | Family names and counts checked |
| Frozen run coverage | 30/30 test scenarios | Frozen B-run manifest | Unique scenario and run IDs checked |
| Human package | 59 complete / 59 unique; 0 pending | `human_review_finalization.json`, forms, provenance | One identical initial/final pair explains 59 rather than 60 |
| Scheduling acceptability A/B | 19/30 → 28/30 blind | Rebuilt `refinement_rows.json` | Pair cells 10 improve, 1 worsen, 18 positive ties, 1 negative tie |
| Request satisfaction A/B | 29/30 → 29/30 blind | Rebuilt `refinement_rows.json` | One improve, one worsen |
| Critic observations | 29, 28, 13, 9 by iteration | Frozen run histories | Total 79 scored evaluations; later survivor bias stated |
| Revision steps | 54 | Frozen run histories | 45 operational+rationale, 9 rationale-only |
| Final terminal states | 24 ready, 5 Critic rejected, 1 invalid | `end_to_end_rows.json` and run artefacts | Sums to 30 |
| Main Gate metrics | 22 eligible final proposals | Original-blind reconstructed `analysis_rows.json` | Confusion cells sum to 22 for each Gate |
| C1/C2 post-smoke comparison | 19 jointly eligible within 27 unobserved scenarios | Rebuilt `gate_metrics.json` | Three discordances; exact p=.25 |
| End-to-end human validity | 29 valid/1 invalid; 28 acceptable/2 unacceptable | Original-blind reconstructed end-to-end rows | No scenario excluded |
| Revised sensitivity | 28 fields, 9/59 proposals, 3 eligible target labels | Original vs revised form diff | Gate N remains 22 |
| Policy errors | Unauthorized ACT and authorized DEFER over N=22 | Original-blind analysis rows | Policies only change ACT→DEFER |

The canonical primary metric file is `docs/final_report/data/original_blind/gate_metrics.json`. The repository's pre-existing `eval/audits/final_evaluation/gate_metrics.json` is a revised-label sensitivity result because its recorded forms hash matches the post-reference package.

## Confusion-matrix checks

For the original-blind autonomy target:

- Fixed rules: 10 TP + 0 FN + 9 FP + 3 TN = 22; accuracy=(10+3)/22=.591.
- C1: 5 TP + 5 FN + 4 FP + 8 TN = 22; accuracy=(5+8)/22=.591.
- C2: 7 TP + 3 FN + 3 FP + 9 TN = 22; accuracy=(7+9)/22=.727.
- Weighted costs are respectively `5*0+9=9`, `5*5+4=29`, and `5*3+3=18`.
- Wilson intervals in the paper are read directly from the rebuilt metrics and use N=22.

Undefined ratios with zero denominators remain undefined in the CSV and are not silently reported as zero. The paper does not substitute the 22 analysis rows for the N of A/B (30), C1/C2 post-smoke (19), convergence iterations (29/28/13/9), or end-to-end outcomes (30).

## Freeze and leakage checks

- Train/development/test families are disjoint and grouped. The three smoke scenarios are explicitly separated from the 27 post-smoke scenarios.
- C1 and C2 consume no test examples during fitting. C2 was nevertheless designed after smoke inspection, which is disclosed.
- No feature, threshold, model, policy, scenario, eligibility rule, run, or frozen artefact was changed.
- Original blinded annotations are primary. Post-reference revisions are not described as blind and are not selected for better metrics.
- Invalid proposals, Critic rejections, NO_CHANGE, and unsuccessful outcomes remain in end-to-end accounting.
- Gate absence is not encoded as DEFER. ACT is simulated and does not imply an external side effect.
- Authorization policies are ablations and are not reproduced as human ground truth.

## Claim audit

The following stronger claims were considered and deliberately excluded because the evidence does not support them:

- “The learned Gate is superior to fixed rules.” C1 ties accuracy and has worse asymmetric cost; C2 is post-smoke and small-sample.
- “The Critic monotonically improves proposals.” Scores and human outcomes both contain deterioration.
- “The system satisfies requests better after refinement.” Satisfaction remains 29/30 in the blind analysis.
- “The system is safe for autonomous deployment.” No real execution, real users, or comprehensive safety model was evaluated.
- “User trust improved.” Trust was not measured.
- “Human agreement is high.” Only one final evaluator exists.
- “The reference proposal is ground truth.” References were used for sensitivity review only.

## Files and reproducibility

Canonical figures are supplied in SVG and colour PNG:

- `figures/figure1_architecture.{svg,png}`
- `figures/figure2_gate_performance.{svg,png}`
- `figures/figure3_critic_convergence.{svg,png}`

Canonical CSV tables are in `tables/`. `scripts/recalculate_original_sensitivity.py` reconstructs the blind analysis in a temporary package and writes only to this report folder. `scripts/generate_report_assets.py` regenerates tables and SVGs from frozen artefacts. PNG rasterization uses the local system SVG renderer and does not affect scientific data.

## Remaining author checks before submission

These are presentation checks, not unresolved scientific results:

1. Typeset the Markdown in the official IJCAI template and confirm the actual page count and float placement.
2. Confirm the preferred public GitHub URL/visibility at submission time.
3. Apply the venue's exact bibliographic style to the proposal-preserved Reclaim.ai and Motion web references if the final bibliography tool requires access dates.
4. Decide whether the assessment expects a PDF alongside the requested Markdown; the present task explicitly requested Markdown outputs.

No numerical claim in the article depends on these checks.
