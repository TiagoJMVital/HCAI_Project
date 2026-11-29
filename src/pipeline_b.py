"""Configuração B: Proposer, validação, Critic e regras fixas de autonomia."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Callable

from critic import CRITIC_POLICY_VERSION, RESULT_CALENDAR_VERSION, critique, final_calendar_view
from llm import LLMError, Provider, RateLimitError
from models import CurrentCriticEvaluation, Proposal
from rules import rule_based_decision


@dataclass(frozen=True)
class CriticSettings:
    threshold: float = 4.0
    max_refinements: int = 3
    min_dimension_score: int = 1

    def __post_init__(self):
        if not 1 <= self.threshold <= 5:
            raise ValueError("critic threshold deve estar entre 1 e 5")
        if not 0 <= self.max_refinements <= 10:
            raise ValueError("max_refinements deve estar entre 0 e 10")
        if not 1 <= self.min_dimension_score <= 5:
            raise ValueError("min_dimension_score deve estar entre 1 e 5")


def _numeric_passed(evaluation: CurrentCriticEvaluation, settings: CriticSettings) -> bool:
    scores = evaluation.scores
    return evaluation.overall >= settings.threshold and min(
        scores.reasoning, scores.coherence, scores.alternatives, scores.clarity
    ) >= settings.min_dimension_score


def _review_feedback(evaluation: CurrentCriticEvaluation, *, numeric_passed: bool) -> str:
    parts = []
    if not numeric_passed:
        parts.append(f"Numeric Critic criteria failed. Scores: {evaluation.scores.model_dump_json()}.")
    if evaluation.plausibility_review.revision_required:
        review = evaluation.plausibility_review
        parts.append(f"Plausibility revision required ({review.severity}): {review.reason} "
                     f"Suggested direction: {review.suggested_improvement} "
                     "The Critic lacks the full user constraints; explain if no better feasible option exists.")
    if evaluation.unresolved_assumptions:
        parts.append("Unverified conditions to reassess: " +
                     str([entry.model_dump() for entry in evaluation.unresolved_assumptions]))
    parts.append(f"Weaknesses: {evaluation.weaknesses}. Actionable feedback: {evaluation.feedback}")
    return " ".join(parts)


def run_config_b(profile, scenario, *, proposer_provider: Provider,
                 critic_provider: Provider, settings: CriticSettings | None = None,
                 proposer_fn: Callable,
                 simulate_fn: Callable,
                 initial_proposal: Proposal | None = None,
                 checkpoint_fn: Callable[[dict, str, int], None] | None = None,
                 resume_record: dict | None = None,
                 record_context: dict | None = None) -> dict:
    """Uma proposta inicial e até `max_refinements` revisões.

    ``checkpoint_fn`` is an optional technical persistence hook.  It receives a
    complete snapshot after each integral stage and has no influence on prompts
    or decisions.  ``resume_record`` may contain such a snapshot; completed LLM
    responses are reused while validation and simulation are deterministically
    replayed and checked before execution continues.
    """
    settings = settings or CriticSettings()
    if initial_proposal is not None:
        initial_proposal = Proposal.model_validate(initial_proposal)
    fresh_record = {
        "configuration": "B", "scenario_id": scenario.id, "family": scenario.family,
        "category": scenario.category,
        "proposer_provider": proposer_provider.name, "proposer_model": proposer_provider.model,
        "proposer_generation_config": proposer_provider.generation_config(),
        "critic_provider": critic_provider.name, "critic_model": critic_provider.model,
        "critic_generation_config": critic_provider.generation_config(),
        "critic_settings": {"threshold": settings.threshold,
                            "max_refinements": settings.max_refinements,
                            "min_dimension_score": settings.min_dimension_score},
        "iterations": [], "initial_proposal": None, "final_proposal": None,
        "final_score": None, "refinements": 0, "critic_accepted": False,
        "decision": None, "reasons": [], "status": "running",
        "critic_input_version": "final_calendar_v1",
        "critic_policy_version": CRITIC_POLICY_VERSION,
        "result_calendar_version": RESULT_CALENDAR_VERSION,
        "final_result_calendar": None,
        "final_unresolved_assumptions": None,
        "uncertainty_history": [],
    }
    if record_context:
        fresh_record.update(deepcopy(record_context))
    if resume_record is None:
        record = fresh_record
    else:
        record = deepcopy(resume_record)
        record.pop("checkpoint", None)
        immutable = (
            "configuration", "scenario_id", "family", "category",
            "proposer_provider", "proposer_model", "proposer_generation_config",
            "critic_provider", "critic_model", "critic_generation_config",
            "critic_settings", "critic_input_version", "critic_policy_version",
            "result_calendar_version",
        )
        if any(record.get(key) != fresh_record.get(key) for key in immutable):
            raise ValueError("checkpoint scientific configuration is incompatible")
        if record_context and any(record.get(key) != value for key, value in record_context.items()):
            raise ValueError("checkpoint provenance is incompatible")
        if not isinstance(record.get("iterations"), list):
            raise ValueError("checkpoint iterations are invalid")
        # Derived state is rebuilt from the persisted integral stages below.
        record.update(status="running", initial_proposal=None, final_proposal=None,
                      final_score=None, refinements=0, critic_accepted=False,
                      decision=None, reasons=[], final_result_calendar=None,
                      final_unresolved_assumptions=None, uncertainty_history=[])
        for key in ("error", "error_stage", "safe_action", "failed_llm_outputs",
                    "llm_diagnostics", "rate_limit_diagnostics",
                    "unresolved_critic_weaknesses", "unresolved_plausibility_review"):
            record.pop(key, None)

    def checkpoint(stage: str, revision: int) -> None:
        if checkpoint_fn is not None:
            checkpoint_fn(deepcopy(record), stage, revision)
    previous: Proposal | None = None
    feedback: str | None = None
    prior_reviews: list[dict] = []

    for revision in range(settings.max_refinements + 1):
        if revision < len(record["iterations"]):
            item = record["iterations"][revision]
            if item.get("index") != revision:
                raise ValueError("checkpoint iteration index is incompatible")
            if item.get("proposer_feedback") != feedback:
                raise ValueError("checkpoint proposer feedback is incompatible")
            if item.get("prior_critic_reviews") != prior_reviews:
                raise ValueError("checkpoint prior reviews are incompatible")
        else:
            item = {"index": revision, "proposer_feedback": feedback,
                    "proposer_source": "replayed" if revision == 0 and initial_proposal is not None else "generated",
                    "proposal": None, "validation": None, "result_calendar": None,
                    "critic_evaluation": None, "acceptance_policy": None,
                    "operations_changed_from_previous": None,
                    "rationale_changed_from_previous": None,
                    "prior_critic_reviews": list(prior_reviews)}
            record["iterations"].append(item)
        if item.get("proposal") is not None:
            proposal = Proposal.model_validate(item["proposal"])
        else:
            try:
                proposal = (initial_proposal if revision == 0 and initial_proposal is not None else
                            proposer_fn(profile, scenario, provider=proposer_provider,
                                        previous=previous, feedback=feedback))
                if getattr(proposer_provider, "last_failed_outputs", None):
                    item["recovered_proposer_outputs"] = proposer_provider.last_failed_outputs
                if getattr(proposer_provider, "last_rate_limit_attempts", None):
                    item["recovered_proposer_rate_limit_attempts"] = proposer_provider.last_rate_limit_attempts
                if getattr(proposer_provider, "last_stream_diagnostics", None):
                    item["proposer_stream_diagnostics"] = proposer_provider.last_stream_diagnostics
            except LLMError as exc:
                record.update(status="proposer_error", error=str(exc),
                              error_stage="proposer", safe_action="no_autonomous_action")
                if exc.failed_outputs:
                    record["failed_llm_outputs"] = exc.failed_outputs
                if exc.diagnostics:
                    record["llm_diagnostics"] = exc.diagnostics
                    if isinstance(exc, RateLimitError):
                        record["rate_limit_diagnostics"] = exc.diagnostics
                checkpoint("proposer_error", revision)
                return record
            item["proposal"] = proposal.model_dump()
            checkpoint("proposer_response", revision)
        if previous is not None:
            item["operations_changed_from_previous"] = proposal.changes != previous.changes
            item["rationale_changed_from_previous"] = proposal.rationale != previous.rationale
        if revision == 0:
            record["initial_proposal"] = item["proposal"]
        record["final_proposal"] = item["proposal"]
        record["final_result_calendar"] = None
        record["final_unresolved_assumptions"] = None
        record["refinements"] = revision
        previous = proposal
        try:
            result_events, validation = simulate_fn(proposal)
            violations = validation["violations"]
            if not isinstance(violations, list) or validation["valid"] != (not violations):
                raise ValueError("inconsistent deterministic validation report")
        except Exception:  # a falha do validador nunca autoriza uma ação
            record.update(status="validation_error", error="falha da validação determinística",
                          error_stage="validation", safe_action="no_autonomous_action")
            checkpoint("validation_error", revision)
            return record
        if item.get("validation") is not None and item["validation"] != validation:
            raise ValueError("checkpoint validation differs from deterministic replay")
        if item.get("validation") is None:
            item["validation"] = validation
            checkpoint("validation", revision)

        if violations:
            feedback = ("Deterministic validation found these operational problems: "
                        + "; ".join(violations)
                        + ". Revise the changes before any Critic assessment.")
            if revision == settings.max_refinements:
                record.update(status="deferred_invalid_proposal", decision="defer",
                              reasons=["validação determinística falhou"] + violations)
                checkpoint("terminal", revision)
                return record
            continue

        if result_events is None:
            record.update(status="validation_error", error="simulação sem calendário final",
                          error_stage="validation", safe_action="no_autonomous_action")
            checkpoint("validation_error", revision)
            return record

        try:
            result_calendar = final_calendar_view(
                result_events, proposal,
                original_ids={event.id for event in scenario.calendar},
                timezone=profile.timezone, version=RESULT_CALENDAR_VERSION)
        except Exception:
            record.update(status="validation_error", error="falha na serialização do calendário final",
                          error_stage="validation", safe_action="no_autonomous_action")
            checkpoint("validation_error", revision)
            return record
        if item.get("result_calendar") is not None and item["result_calendar"] != result_calendar:
            raise ValueError("checkpoint calendar differs from deterministic replay")
        if item.get("result_calendar") is None:
            item["result_calendar"] = result_calendar
            record["final_result_calendar"] = result_calendar
            checkpoint("simulation", revision)
        record["final_result_calendar"] = result_calendar

        if item.get("critic_evaluation") is not None:
            persisted_evaluation = {key: value for key, value in item["critic_evaluation"].items()
                                    if key != "overall"}
            evaluation = CurrentCriticEvaluation.model_validate(persisted_evaluation)
            if item["critic_evaluation"].get("overall") != evaluation.overall:
                raise ValueError("checkpoint Critic overall score is incompatible")
        else:
            try:
                evaluation = critique(proposal, final_calendar=result_calendar,
                                      technical_validation=validation,
                                      prior_reviews=prior_reviews, provider=critic_provider)
                if getattr(critic_provider, "last_failed_outputs", None):
                    item["recovered_critic_outputs"] = critic_provider.last_failed_outputs
                if getattr(critic_provider, "last_rate_limit_attempts", None):
                    item["recovered_critic_rate_limit_attempts"] = critic_provider.last_rate_limit_attempts
                if getattr(critic_provider, "last_stream_diagnostics", None):
                    item["critic_stream_diagnostics"] = critic_provider.last_stream_diagnostics
            except LLMError as exc:
                record.update(status="critic_error", error=str(exc),
                              error_stage="critic", safe_action="no_autonomous_action")
                if exc.failed_outputs:
                    record["failed_llm_outputs"] = exc.failed_outputs
                if exc.diagnostics:
                    record["llm_diagnostics"] = exc.diagnostics
                    if isinstance(exc, RateLimitError):
                        record["rate_limit_diagnostics"] = exc.diagnostics
                checkpoint("critic_error", revision)
                return record
            item["critic_evaluation"] = evaluation.model_dump() | {"overall": evaluation.overall}
            checkpoint("critic_response", revision)
        assumptions = [entry.model_dump() for entry in evaluation.unresolved_assumptions]
        item["unresolved_assumptions"] = assumptions
        record["final_unresolved_assumptions"] = assumptions
        record["uncertainty_history"].append({"iteration": revision, "unresolved_assumptions": assumptions})
        record["final_score"] = evaluation.overall
        numeric_passed = _numeric_passed(evaluation, settings)
        plausibility_revision_required = evaluation.plausibility_review.revision_required
        revision_causes = (["numeric_criteria_failed"] if not numeric_passed else []) + (
            ["plausibility_revision_required"] if plausibility_revision_required else [])
        acceptance_policy = {
            "numeric_criteria_passed": numeric_passed,
            "plausibility_revision_required": plausibility_revision_required,
            "accepted": not revision_causes,
            "revision_causes": revision_causes,
        }
        if item.get("acceptance_policy") is not None and item["acceptance_policy"] != acceptance_policy:
            raise ValueError("checkpoint acceptance policy is incompatible")
        item["acceptance_policy"] = acceptance_policy
        if not revision_causes:
            decision, reasons = rule_based_decision(proposal, scenario.calendar, violations)
            record.update(status="proposal_ready", critic_accepted=True,
                          decision=decision, reasons=reasons or ["regras fixas permitem act"])
            checkpoint("terminal", revision)
            return record

        prior_reviews.append({
            "iteration": revision,
            "proposal": proposal.model_dump(mode="json"),
            "result_calendar": result_calendar,
            "plausibility_review": evaluation.plausibility_review.model_dump(),
            "unresolved_assumptions": assumptions,
            "weaknesses": evaluation.weaknesses,
            "feedback": evaluation.feedback,
        })
        feedback = _review_feedback(evaluation, numeric_passed=numeric_passed)
        if revision == settings.max_refinements:
            record.update(status="deferred_critic_threshold", decision="defer",
                          reasons=revision_causes,
                          unresolved_critic_weaknesses=evaluation.weaknesses,
                          unresolved_plausibility_review=(evaluation.plausibility_review.model_dump()
                              if plausibility_revision_required else None))
            checkpoint("terminal", revision)
            return record

    raise AssertionError("limite do ciclo de revisão ultrapassado")
