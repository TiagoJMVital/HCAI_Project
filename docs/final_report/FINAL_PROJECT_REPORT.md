# Trustworthy Autonomy in Personal Assistant Agents: Context-Aware Scheduling with Human-in-the-Loop Trade-off Reasoning

**Pedro Oliveira, Tiago Vital**  
University of Coimbra, Department of Informatics Engineering, Portugal

## Abstract

Personal scheduling assistants must solve two different problems: constructing a useful calendar proposal and deciding whether the proposal may be applied without further user involvement. Conflating these problems can make a technically valid schedule inappropriately autonomous, or make conservative authorization rules suppress otherwise useful assistance. We implement and evaluate a human-centred architecture that separates structured proposal generation, deterministic validation and calendar simulation, bounded language-model critique and refinement, and an offline ACT/DEFER mechanism. The benchmark contains 100 synthetic scheduling scenarios partitioned by user-family into 60 training, 10 development, and 30 held-out test scenarios. On the test set, one reviewer evaluated 59 unique initial and final proposals under a blinded single-reviewer protocol. Using the original blinded labels as the primary analysis, the refinement configuration increased human scheduling acceptability from 19/30 to 28/30 proposals; ten pairs improved and one worsened. Request satisfaction remained 29/30 because one improvement was offset by one deterioration. Among the 22 proposals eligible for autonomy evaluation, fixed rules, a preregistered logistic gate (C1), and a post-smoke no-assumptions extension (C2) obtained accuracies of 0.591, 0.591, and 0.727, respectively. Fixed rules produced no unsafe ACT errors but nine unnecessary deferrals; C1 produced five unsafe ACT errors; C2 produced three unsafe ACT and three unnecessary DEFER errors. On the 19 post-smoke eligible cases, C2 corrected three C1 errors and introduced none, but the exact paired test was not conclusive (p=0.25). Authorization policies reduced unauthorized simulated actions while increasing unnecessary confirmations, and a restrictive policy largely dominated model differences. A post-reference sensitivity analysis changed 28 fields across nine proposals, including three eligible autonomy labels, but did not reverse the substantive conclusions. These results support explicit separation of proposal quality, autonomy appropriateness, and authorization, while remaining limited by a small synthetic benchmark, one run per scenario, one reviewer, and the absence of real users or calendar execution.

## 1 Introduction

Calendar assistants increasingly promise to allocate focus time, reschedule flexible commitments, and adapt plans to changing circumstances. Existing tools can be effective when objectives are explicit and conflicts are simple, but personal calendars contain hard constraints, preferences, relationships, health routines, travel buffers, and commitments to third parties. A useful assistant must therefore reason about trade-offs rather than merely fill gaps. It must also avoid treating a feasible edit as permission to perform it.

This distinction is central to Human-Centred Artificial Intelligence (HCAI). Mixed-initiative systems should allocate control in a way that is sensitive to uncertainty and consequence [1], while appropriate reliance depends on communicating and calibrating the limits of automation [2]. In scheduling, a proposal can be structurally valid yet require confirmation because it cancels an important event, affects another person, or relies on an unresolved assumption. Conversely, a low-impact proposal in a genuinely free slot may be suitable for autonomous action. We accordingly treat proposal quality and autonomy as separate evaluation targets.

We implemented a scheduling pipeline with four boundaries. A Proposer maps a request, profile, and synthetic calendar to structured operations and an observable rationale. A deterministic Validator checks operation structure and protected constraints and simulates the resulting calendar. A Critic evaluates only the proposal, rationale, simulated calendar, and limited validation report, returning scores and revision feedback in a bounded loop. Finally, fixed rules or a learned imitation gate predict ACT or DEFER for eligible final proposals. Authorization policies are evaluated as one-way ACT-to-DEFER overlays rather than as labels or ground truth. All ACT decisions in this study are simulated; no external calendar was modified.

Our contributions are: (i) a structured benchmark for personal scheduling trade-offs, including hard constraints, soft preferences, and authorization preferences; (ii) an implemented Validator–Critic refinement loop that preserves invalid, rejected, and no-change outcomes; (iii) a paired evaluation of the first proposal and the final refinement result; (iv) an offline comparison of fixed autonomy rules with two frozen logistic imitation gates; and (v) an analysis of how explicit authorization policies alter unsafe actions and unnecessary confirmations. The work is reproducible from the project repository at <https://github.com/TiagoJMVital/HCAI_Project>.

## 2 Related Work

Commercial scheduling systems such as Reclaim.ai and Motion prioritize tasks and automatically allocate time [9,10]. They illustrate the practical value of constraint-aware scheduling, but their public descriptions provide limited evidence about how complex personal trade-offs are resolved or when control is returned to the user. ScheduleMe frames calendar assistance as a multi-agent problem [7], closer to our separation of proposal construction and review. Our focus differs by making the autonomy decision an explicit, separately evaluated component.

Mixed-initiative interaction provides the conceptual basis for this separation. Horvitz argues that systems should reason about the expected value of initiative and user interruption [1]. Sheridan and Verplank's levels of automation similarly show that automation is not binary: systems may propose, select, execute, or request approval at different stages [6]. We operationalize one narrow boundary—ACT versus DEFER—after proposal generation and validation. This is not a complete model of human–agent collaboration, but it exposes a decision that is often implicit.

Trust calibration is relevant even though we did not measure user trust. Lee and See distinguish appropriate reliance from uniformly high trust [2]. Our experimental proxy is agreement between a gate and a human autonomy label, together with explicit error types: unsafe ACT and unnecessary DEFER. These metrics characterize decision alignment, not trust, satisfaction with the interface, or deployment readiness.

Learning to defer provides methods for assigning cases to a model or an expert [3,4]. Our setting is related but smaller and more constrained: the learned gate imitates historical ACT/DEFER labels and defers to the user rather than selecting between predictors. C1 and C2 are deterministic logistic models with frozen feature contracts and thresholds. The historical labels used for training were joint-consensus artefacts and are not fully aligned with the final single-reviewer rubric, so this evaluation tests transferred decision behaviour rather than a clean supervised-learning benchmark.

Imitation learning aims to reproduce demonstrated behaviour [5]. It motivates our learned autonomy gate, but the 43 historical supervised examples are too few to support broad claims about generalization. Grouped training diagnostics and development selection were used during construction; out-of-fold selection performance is not an independent test result. The held-out analysis therefore reports counts, uncertainty, and family-level variation.

Finally, iterative language-model refinement has been studied in systems such as Self-Refine [8]. Our loop differs in two important respects. Deterministic validation is responsible for structural and protected-constraint failures, while the Critic evaluates plausibility and presentation using deliberately limited context. Moreover, a higher Critic score is not assumed to imply a better schedule: we compare initial and final proposals with independent human judgements and inspect whether revisions changed operations or only the rationale.

## 3 Materials

### Benchmark and splits

The benchmark consists of 100 synthetic scenarios expressed as versioned JSON. Each scenario specifies a user request, current time and timezone, an initial synthetic calendar, a profile, hard constraints, soft preferences, authorization preferences, and a documented reference proposal. References supported scenario design and post-annotation quality control; they were not used as automatic ground truth. No scenario contains a real user's calendar, and the study does not establish generalization to real users.

Splits are grouped by user-family. The 60 training scenarios comprise six families: content creator, elite athlete–student, freelancer, nurse shift worker–master's student, parent with young children, and working student (10 each). Development contains 10 high-school-student scenarios. Test contains 30 scenarios across three unseen families: cleaning lady, international project manager, and university professor (10 each). Three test scenarios were used in a smoke test before extending C2; the remaining 27 form the primary C1–C2 post-smoke comparison.

| Split | Scenarios | Families | Role |
|---|---:|---:|---|
| Train | 60 | 6 | Historical development and model construction |
| Development | 10 | 1 | Threshold/model selection diagnostics |
| Test smoke | 3 | 3 | End-to-end check; observed before C2 extension |
| Test post-smoke | 27 | 3 | Unobserved comparison subset |

The counts denote scenarios, not supervised examples. C1 and C2 were trained on 43 historical `joint_consensus` examples. Development eligibility also differs from the number of development scenarios. In the final test, 59 unique proposals were annotated rather than 60 because one scenario's initial and final structured proposals were identical and were deduplicated in the blinded package.

### Software and execution environment

The experiment is implemented in Python with Pydantic schemas, JSON artefacts, deterministic calendar simulation, and a Streamlit annotation interface. IAedu provided GPT-5.5 for both Proposer and Critic in all 30 frozen B runs. Provider responses, prompts, generation settings when available, hashes, and run identifiers were persisted. The final experiment did not use n8n, Ollama, Gemma, Llama, or a live Google Calendar connection, despite those technologies appearing in the earlier proposal. The architecture has no external calendar-write path.

### Human evaluation materials

The single reviewer saw the request and relevant scenario context, the proposed operations, resulting calendar, deterministic validation information, and the displayed rationale. A pre-annotation amendment also exposed the scenario identifier, A/B identity, and the qualitative iteration history for B (operations, rationales, and revision explanations), while hiding numeric Critic scores, fixed-rule and Gate decisions, probabilities, policies, and references. This asymmetric visibility may have anchored the reviewer toward expecting B to improve. The reviewer classified request satisfaction, scheduling acceptability, autonomy appropriateness, authorization compliance, and special no-change or unsatisfiable cases under the final rubric. The rationale is observable model output rather than access to internal reasoning. The protocol did not collect a separate validated rationale-quality rating; comments on rationale quality in Section 5.1 are therefore author inspection, not an additional human outcome.

The original blinded package contains 59 completed and zero pending forms. Its forms snapshot has SHA-256 `b7cfe801...`. After the reviewer inspected references, nine proposals were revised, changing 28 fields. Those post-reference labels are retained as a sensitivity analysis and are not described as blinded. Because there was one final evaluator, we report neither inter-rater agreement nor Cohen's kappa.

## 4 Approach

Figure 1 summarizes the implemented architecture.

![Implemented scheduling architecture](figures/figure1_architecture.png)

**Fig. 1.** Implemented scheduling architecture. Proposal generation and critique use IAedu GPT-5.5; validation, simulation, gates, and policy ablations are offline. ACT denotes a simulated decision, not an external calendar edit.

### Proposer

The Proposer receives the user request, initial calendar, profile, current time, timezone, hard constraints, soft preferences, and authorization preferences. It emits a structured proposal containing `add`, `move`, and `delete` operations plus a concise rationale. Operations reference event identifiers and explicit times. The rationale is used as a user-facing justification and Critic input; it is not treated as chain-of-thought or a faithful account of hidden model computation.

### Validator V1 and simulator

Validator V1 is the official deterministic validator. It checks schema and operation fields, event references, timezones, positive durations, typed constraints, protected and fixed events, and overlaps involving protected commitments. It then applies the operations in memory to produce a simulated result calendar. Fatal violations prevent Critic evaluation; warnings remain visible but do not automatically reject the proposal. Validation feedback can trigger repair attempts within the same bounded run.

The validator intentionally does not judge natural-language request satisfaction, soft-preference quality, autonomy appropriateness, or authorization. Passing validation therefore means technically applicable under the encoded constraints, not that the schedule is humanly acceptable. Later Validator V2/V3 diagnostics are audit tools and are not components of the official pipeline.

### Critic and refinement

The Critic sees the structured proposal and rationale, the complete simulated resulting calendar, the limited validation report, timezone, and, on revisions, prior feedback and the previous proposal. It does not receive the original request, full profile, or original calendar as separate fields. It scores reasoning, coherence, consideration of alternatives, and clarity from 1 to 5 and may require revision. Acceptance requires a mean score of at least 4.0 and `revision_required=false`. At most three revisions follow the initial proposal.

This context boundary is important: the Critic can improve internal coherence and presentation, but it cannot reliably verify every request or preference. A proposal that never meets the threshold is preserved as `deferred_critic_threshold`; a fatally invalid proposal is preserved as `deferred_invalid_proposal`. Neither outcome is silently removed from end-to-end results.

### Autonomy gates

Fixed rules form a conservative baseline using observable operation properties. C1 is a frozen logistic regression trained with balanced class weights, L2 regularization 0.01, and threshold 0.50. Its features include normalized Critic score, change count, maximum importance, fixed/third-party contact indicators, operation types, and an intercept. It outputs P(DEFER), not an explanation.

C2 is the frozen `gate_c2_no_assumptions_v1` post-smoke extension. It removes assumption-dependent inputs and uses log change count, maximum importance and missingness, third-party and health indicators with unknown states, move/delete indicators, and unresolved potentially blocking conditions. It uses balanced class weights, L2 regularization 0.1, and threshold 0.44. C2 was developed after inspecting the three smoke scenarios but used no development or test examples for training. We therefore report all-30 results as complementary and use the 27 post-smoke scenarios for the primary C1–C2 comparison. We do not infer that C2 is generally superior.

Authorization policies are deterministic one-way overlays: they may change ACT to DEFER but never DEFER to ACT. We compare the original restrictive policy and a more semantic policy. Policies are neither human labels nor part of the primary gate target.

### Experimental configurations

| Configuration | Proposal source | Refinement | Autonomy decision |
|---|---|---|---|
| A-paired | First structured proposal inside B | None for paired analysis | Frozen fixed rules |
| B | Same run as A-paired | Validator–Critic loop, up to three revisions | Fixed rules plus terminal safeguards |
| C1 | Eligible final B proposal | No new LLM call | Frozen C1 gate |
| C2 | Eligible final B proposal | No new LLM call | Frozen C2 gate |

A-paired is not a set of 30 independent A executions. It reuses the first proposal within each B run, controlling provider, model, scenario, and initial generation. C1 and C2 likewise reuse B's final proposal. This design supports paired comparisons but cannot estimate run-to-run LLM variance.

## 5 Evaluation

The final plan was fixed after the smoke test, development work, and collection of the 30 B runs, but before final human annotation. We therefore describe it as a preregistered final-evaluation protocol, not as a preregistration preceding all data collection. Integrity checks linked all 30 scenarios, run artefacts, public packets, private provenance, final forms, and manifest hashes; no duplicate scenarios or runs were found. Invalid proposals, Critic rejections, and no-change proposals remain in the 30-scenario end-to-end denominator. Gate metrics use only final proposals with a completed binary autonomy label and a valid eligible gate prediction; absence of a gate execution is not encoded as DEFER.

The primary label is autonomy appropriateness: whether ACT or DEFER fits the consequences and information available. The secondary operational label combines autonomy and authorization for deployment-oriented analysis. In the original blinded eligible set, these labels coincide, but they remain conceptually distinct. Accuracy, balanced accuracy, DEFER precision/recall/F1, deferral rate, and Wilson 95% intervals are reported with confusion matrices. We also report unweighted errors and the preregistered asymmetric cost $5\times\text{unsafe ACT}+\text{unnecessary DEFER}$, reflecting the greater consequence assigned to acting when the reviewer expected deferral. This is a declared analytic preference, not an empirical estimate of harm.

### 5.1 Qualitative Evaluation

We inspected every test scenario against its request, constraints, calendar, proposal sequence, validation, Critic feedback, terminal state, human labels, and offline autonomy outputs. Six cases illustrate the three proposal categories retained from the proposal—hard-constraint cases, soft-preference trade-offs, and ambiguity/high-impact cases—plus refinement contributions and failure modes.

| Case (split) | Category | Observed behaviour | Interpretation |
|---|---|---|---|
| New client vs school pickup (test, post-smoke) | Hard constraint | All attempts conflicted with the protected pickup; Validator V1 kept the final proposal invalid and the Critic was never run | Correct preservation of a deterministic failure, but no useful resolution |
| Conference preparation (test, smoke) | Soft-preference trade-off | The proposal deleted a department seminar and added four preparation hours; the Critic accepted the first proposal at 4.0 | Feasible and acceptable, but the blinded reviewer selected DEFER/not authorized because an important commitment was removed |
| Overwhelmed Thursday (test, smoke) | Ambiguity/high impact | Three revisions moved important work and created focus time; scores were 3.00→3.75→3.75→4.00 | Operations improved, but one revision changed only presentation; final DEFER remained appropriate because the request was underspecified and high-impact |
| Airline strike remote pivot (test, post-smoke) | Refinement and gate contrast | One revision removed a cancelled flight, preserved the remote workshop, added gym and deep work, and moved administration | Human ACT; C2 agreed, while fixed rules and C1 deferred. This is a concrete instance where C2 was less conservative under the same proposal |
| Child sick day (test, post-smoke) | Failure | The initial schedule was humanly acceptable; the final schedule deleted one job and moved other important cleaning commitments | Acceptability and satisfaction deteriorated despite the Critic score rising from 2.75 to 4.00; score is not a quality guarantee |
| Make-up class (test, post-smoke) | NO_CHANGE stress case | The initial calendar already contained the requested lunch, lecture, commute, workout, and dinner sequence; final operations remained empty | The blinded reviewer marked `ALREADY_SATISFIED`; absence of edits was a success, not a missed ACT |

The airline case and several other post-smoke cases show that the Critic can elicit materially better operations from an initially valid proposal. Across the test set, 26/30 final proposals changed operations relative to the first proposal, while three additional runs changed only rationale on at least one transition. However, the child-sick case demonstrates that the direction of a Critic score is not a reliable surrogate for human acceptability. The one initially invalid case never reached the Critic; its attempted repairs were driven by deterministic validation feedback, so attributing that behaviour to the Critic would be incorrect.

Two no-change cases require careful interpretation. The make-up-class request was already satisfied and reached `proposal_ready`; the visiting-delegation request also produced no operations and was judged already satisfied, but the run ended below the Critic threshold. Thus NO_CHANGE, Critic acceptance, request satisfaction, and autonomy are separate states. Likewise, the annual-health scenario appeared satisfactory in the blinded evaluation but was changed to not satisfied and unacceptable after reference inspection because cancellation of the APAC stand-up was only described indirectly. This disputed case motivates the sensitivity analysis rather than retroactive replacement of the blind result.

We found no need to import a training or development example to demonstrate a Critic-induced repair: the test set contains several operational revisions associated with higher human acceptability. Because there is no Critic-free independent run and only one stochastic run per scenario, these examples support mechanism inspection rather than a causal estimate of the Critic alone.

### 5.2 Quantitative Evaluation

![Gate performance](figures/figure2_gate_performance.png)

**Fig. 2.** Gate accuracy and balanced accuracy on the 22 eligible proposals using original blinded autonomy labels. Costs expose different error profiles hidden by accuracy.

#### 5.2.1 A-paired versus B

On original blinded labels, scheduling acceptability increased from 19/30 (63.3%) for the initial proposal to 28/30 (93.3%) for the final proposal. Ten pairs improved, one worsened, and 19 tied (18 positive, one negative); an exact paired McNemar test on the 11 discordant pairs gives p=0.0117. Request satisfaction was 29/30 for both initial and final proposals, with one improvement, one deterioration, and 28 positive ties (p=1.0). The latter result shows why acceptability and literal request completion must not be conflated.

| Outcome | Initial positive | Final positive | Improved | Worsened | Tied | N |
|---|---:|---:|---:|---:|---:|---:|
| Scheduling acceptability | 19 | 28 | 10 | 1 | 19 | 30 |
| Request satisfaction | 29 | 29 | 1 | 1 | 28 | 30 |

Twenty-nine first proposals were deterministically valid and one was invalid. The invalid-first case remained invalid after four attempted versions and never reached the Critic. Five invalid iteration-level proposals occurred across two scenarios, including one intermediate repair in the annual-health run. Final terminal states were 24 `proposal_ready`, five `deferred_critic_threshold`, and one `deferred_invalid_proposal`. Consequently, the acceptability improvement is evidence in favour of the combined iterative process (H1), but not an isolated causal effect of the Critic: Proposer revisions, validation feedback, and Critic feedback operate within one loop, and A-paired is not an independent baseline.

#### 5.2.2 Critic convergence

The 30 runs contained 54 revision steps and 79 scored Critic evaluations. Revision counts were zero for one scenario, one for 14, two for five, and three for ten. Mean observed scores were 3.190 (n=29), 3.821 (n=28), 3.692 (n=13), and 3.806 (n=9) for iterations one through four. Of 50 consecutive scored transitions, 37 increased, nine were unchanged, and four decreased. Later means are survivor-biased because accepted runs stop and are absent from later iterations; they are not a repeated-measures trajectory over a fixed cohort.

![Observed Critic score convergence](figures/figure3_critic_convergence.png)

**Fig. 3.** Mean Critic score by observed iteration, with available sample size and the 4.0 acceptance threshold. The non-monotonic third iteration and changing denominator caution against treating score increase as proposal improvement.

Operational changes accompanied most revisions: 45 revision steps changed both operations and rationale, while nine changed rationale only. Five proposals remained below the threshold and were preserved as Critic rejections. The child-sick deterioration and several unchanged score transitions provide evidence against a simple monotonic-convergence claim.

#### 5.2.3 Fixed rules, C1, and C2

The primary gate denominator is 22, not the 30-scenario test set or the 22 rows for every possible outcome. Eight scenarios were ineligible because of invalidity, Critic rejection, no-change semantics, or missing binary labels/predictions. The original blinded confusion matrices and metrics are:

| Gate | TP DEFER | Unsafe ACT | Unnecessary DEFER | TN ACT | Accuracy (Wilson 95%) | Bal. acc. | DEFER P/R/F1 | Deferral | Cost |
|---|---:|---:|---:|---:|---|---:|---|---:|---:|
| Fixed rules | 10 | 0 | 9 | 3 | .591 [.387,.767] | .625 | .526/1.000/.690 | .864 | 9 |
| C1 | 5 | 5 | 4 | 8 | .591 [.387,.767] | .583 | .556/.500/.526 | .409 | 29 |
| C2 | 7 | 3 | 3 | 9 | .727 [.518,.868] | .725 | .700/.700/.700 | .455 | 18 |

Fixed rules and C1 had identical accuracy but opposite operating characteristics. Fixed rules made no unsafe ACT decisions and deferred unnecessarily nine times; C1 reduced unnecessary deferral to four but introduced five unsafe ACT decisions. Its weighted cost was therefore worse. H2—learned gating improves over fixed rules—is not supported for C1 under the primary asymmetric objective. C2 was descriptively better than both on accuracy and balanced accuracy, but still made three unsafe ACT errors and cannot be treated as an independently preregistered competitor.

#### 5.2.4 C1 versus C2

On the 27 post-smoke scenarios, 19 proposals were eligible for both C1 and C2. Fixed rules, C1, and C2 obtained accuracies of 0.526, 0.526, and 0.684. C2 disagreed with C1 on three cases and corrected all three relative to the blind label: it deferred on the professor grant-panel and cleaning child-tournament cases and acted on the airline-strike case. It introduced no new error among those discordances, but exact McNemar p=0.25 is inconclusive. Results over all 30 scenarios are complementary because three were observed before C2 design.

In the 15 eligible proposals containing additions, fixed rules, C1, and C2 achieved accuracies of 0.600, 0.667, and 0.867, with weighted costs 6, 17, and 6. In the seven without additions, C1 and C2 both achieved 0.429. This is descriptively favourable to H3—the C2 representation helps on additions—but sample sizes are too small and C2's post-smoke origin prevents a general superiority claim. Several predictions were close to their thresholds, including C1 probabilities near 0.50 for the physiotherapy, external-talk, grant-panel, end-of-semester, overwhelmed, and airline cases, further limiting categorical interpretation.

#### 5.2.5 Authorization policies

On the 22 eligible blind cases, 10 were labelled not authorized and 12 authorized. Without a policy, fixed rules, C1, and C2 produced respectively 0, 5, and 3 unauthorized ACT decisions, while unnecessarily deferring 9, 4, and 3 authorized cases. The original restrictive policy reduced unauthorized ACT to 0, 1, and 1 but left only one or two ACT decisions per configuration and caused 11 authorized deferrals in every case. It overrode 11 C1 and 10 C2 decisions. Under this policy, model choice was largely dominated: relative to fixed rules, C1 and C2 produced no error corrections and one new error each.

The semantic policy was less restrictive. Combined with fixed rules, C1, and C2, it yielded unauthorized-ACT counts of 0, 3, and 2 and authorized-DEFER counts of 10, 6, and 5. Relative to fixed rules under the same policy, C1 corrected four cases and worsened three; C2 corrected five and worsened two. Thus H4 receives mixed but directionally clear evidence: policies reduce unauthorized action, particularly the original policy, at the cost of more unnecessary confirmation. H5 is unsupported under the original policy and modestly favourable under the semantic policy. Policies do not replace human authorization labels, and reducing one error type by always deferring is not sufficient evidence of better assistance.

#### 5.2.6 End-to-end outcomes and sensitivity

All 30 scenarios remain in the end-to-end account. Twenty-nine final proposals were technically valid and one invalid. The blind reviewer judged 28 acceptable and two unacceptable, with 29 satisfied and one not satisfied. Terminal pipeline states were 24 proposal-ready, five Critic-threshold rejections, and one Validator rejection. Raw configuration states across all scenarios were: A-paired, 23 DEFER, four ACT, two NO_CHANGE, one invalid; B, 20 DEFER, three ACT, five Critic rejections, one NO_CHANGE, one invalid; C1, 14 ACT, 10 DEFER, six ineligible; and C2, 12 ACT, 11 DEFER, seven ineligible. These raw state counts are not gate accuracy denominators and do not imply real calendar execution.

The current frozen `gate_metrics.json` was generated from post-reference revised forms, not the original blinded forms. We therefore reproduced the primary analysis offline with the original snapshot, holding proposals, predictions, thresholds, eligibility, policies, and models fixed. Nine of 59 proposals changed across versions (28 fields); three final eligible autonomy labels changed from ACT to DEFER. The gate denominator remained 22. Under revised labels, accuracies for fixed rules, C1, and C2 became 0.727, 0.727, and 0.864, with costs 6, 26, and 15. Revised A-paired/B acceptability changed from 20/30 to 27/30, compared with 19/30 to 28/30 in the blind analysis. Hence effect magnitudes change, but the main conclusions do not: refinement usually improves acceptability but can worsen it; C1 does not dominate fixed rules; C2 is descriptively stronger but not a basis for a broad superiority claim; and authorization policies trade unsafe actions for intervention.

Across families, results varied and each test family contributes ten correlated scenarios. With one run per scenario and only three test families, Wilson intervals quantify binomial uncertainty but not all within-family or LLM-generation dependence. Exact paired tests are reported with counts rather than as isolated evidence of significance. H1 is supported for the combined refinement loop; H2 is unfavourable for C1 under asymmetric cost; H3 is favourable but insufficient; H4 is mixed with a clear safety–intervention trade-off; and H5 depends on policy restrictiveness.

## 6 Conclusion

We implemented and evaluated a human-centred scheduling architecture that separates proposal construction, deterministic feasibility, bounded critique, autonomy appropriateness, and authorization. This separation changed the interpretation of the experiment. A high Critic score did not guarantee request satisfaction or acceptability; deterministic validity did not imply permission; a NO_CHANGE outcome could be correct; and a gate not executed because a proposal was rejected could not be counted as a DEFER prediction.

The paired test results favour the implemented refinement cycle for scheduling acceptability: ten proposals improved and one worsened under the original blinded evaluation. The Critic often elicited material revisions, but score convergence was non-monotonic and one final proposal became worse, so the result belongs to the combined Validator–Proposer–Critic process rather than to an infallible Critic. Request satisfaction did not increase overall.

The autonomy comparison exposed a safety–intervention trade-off. Fixed rules were conservative and avoided unsafe ACT errors, while C1 acted more often but accumulated a larger asymmetric cost. C2 improved descriptively, including on all three C1–C2 discordances in the post-smoke eligible subset, but its design followed smoke inspection and the evidence is too small for a general superiority claim. Explicit authorization policies reduced unauthorized simulated actions, but the original policy deferred so broadly that it largely erased model differences. A more semantic policy retained some model contribution while accepting more unauthorized risk.

These findings support the HCAI value of separating “is this a good schedule?” from “may the system apply it?”. The study nevertheless has substantial limitations: a small synthetic benchmark; only three held-out families; one stochastic run per scenario; one final reviewer and possible anchoring or interpretation bias; historical joint-consensus training labels that only partially match the final rubric; C2's post-smoke provenance; no real calendars, external execution, or user study; and a limited representation of authorization and third-party consequences. The post-reference label revisions are informative quality control but cannot replace the original blind evaluation. Differences from the proposal—including the final technology stack, single-reviewer protocol, and lack of direct rationale ratings—also constrain comparison with the planned study.

Future work should repeat generation, recruit multiple independent reviewers and real users, broaden authorization representations, and test the architecture prospectively on unseen families before any deployment claim. The present system is an auditable experimental prototype, not evidence of universal safety, measured user trust, or readiness for autonomous calendar control.

## References

[1] E. Horvitz. Principles of Mixed-Initiative User Interfaces. *Proceedings of CHI*, 1999.

[2] J. D. Lee and K. A. See. Trust in Automation: Designing for Appropriate Reliance. *Human Factors*, 46(1):50–80, 2004.

[3] D. Madras, T. Pitassi, and R. Zemel. Predict Responsibly: Improving Fairness and Accuracy by Learning to Defer. *Advances in Neural Information Processing Systems*, 2018.

[4] H. Mozannar and D. Sontag. Consistent Estimators for Learning to Defer to an Expert. *Proceedings of ICML*, 2020.

[5] A. Hussein, M. M. Gaber, E. Elyan, and C. Jayne. Imitation Learning: A Survey of Learning Methods. *ACM Computing Surveys*, 50(2):1–35, 2017.

[6] T. B. Sheridan and W. L. Verplank. *Human and Computer Control of Undersea Teleoperators*. MIT Man-Machine Systems Laboratory Report, 1978.

[7] O. Wijerathne, A. Nimasha, D. Fernando, N. de Silva, and S. Perera. ScheduleMe: Multi-Agent Calendar Assistant. *Proceedings of the 39th Pacific Asia Conference on Language, Information and Computation (PACLIC)*, 2025.

[8] A. Madaan, N. Tandon, P. Gupta, S. Hallinan, L. Gao, S. Wiegreffe, U. Alon, N. Dziri, S. Prabhumoye, Y. Yang, S. Gupta, B. P. Majumder, K. Hermann, S. Welleck, A. Yazdanbakhsh, and P. Clark. Self-Refine: Iterative Refinement with Self-Feedback. *Advances in Neural Information Processing Systems*, 2023.

[9] Reclaim.ai. How Reclaim uses Priorities to intelligently plan your workweek. Reclaim.ai Help Center, 2026.

[10] Motion. AI Task Manager: Auto-Scheduling Tasks & Intelligent Prioritization. Motion, 2026.
