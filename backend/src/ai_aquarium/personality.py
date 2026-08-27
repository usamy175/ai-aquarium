import hashlib
import random
from collections.abc import Sequence
from dataclasses import dataclass

from ai_aquarium.domain import (
    ActionDecisionEvaluation,
    ActionType,
    AgentState,
    Personality,
    PersonalityModifier,
    PersonalityTrait,
)

PERSONALITY_LOW = 18
PERSONALITY_HIGH = 82
PERSONALITY_JITTER = 2


@dataclass(frozen=True)
class PersonalityInfluenceParameters:
    work_responsibility_max: float = 0.08
    work_ambition_max: float = 0.06
    duty_wander_responsibility_max: float = 0.04
    maintenance_responsibility_max: float = 0.015
    impulsivity_max: float = 0.02
    social_sociability_max: float = 0.16
    near_choice_margin: float = 0.08
    survival_hunger_start: float = 75.0
    survival_hunger_critical: float = 95.0
    survival_energy_start: float = 25.0
    survival_energy_critical: float = 10.0


def _stable_seed(value: str) -> int:
    digest = hashlib.sha256(value.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], byteorder="big")


def generate_personalities(
    seed: int, agent_ids: Sequence[str]
) -> dict[str, Personality]:
    """Generate order-independent, moderately stratified seeded personalities."""
    ordered_ids = sorted(agent_ids)
    if not ordered_ids:
        return {}
    if len(ordered_ids) == 1:
        strata = [50]
    else:
        width = PERSONALITY_HIGH - PERSONALITY_LOW
        strata = [
            round(PERSONALITY_LOW + width * index / (len(ordered_ids) - 1))
            for index in range(len(ordered_ids))
        ]

    values_by_agent: dict[str, dict[str, int]] = {
        agent_id: {} for agent_id in ordered_ids
    }
    for trait in PersonalityTrait:
        trait_values = list(strata)
        shuffle_rng = random.Random(_stable_seed(f"{seed}:personality:{trait.value}"))
        shuffle_rng.shuffle(trait_values)
        for agent_id, value in zip(ordered_ids, trait_values, strict=True):
            jitter_rng = random.Random(
                _stable_seed(f"{seed}:personality:{trait.value}:{agent_id}:jitter")
            )
            jitter = jitter_rng.randint(-PERSONALITY_JITTER, PERSONALITY_JITTER)
            values_by_agent[agent_id][trait.value] = max(
                0, min(100, value + jitter)
            )

    return {
        agent_id: Personality(**values)
        for agent_id, values in values_by_agent.items()
    }


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _smoothstep(value: float, low: float, high: float) -> float:
    normalized = _clamp((value - low) / (high - low))
    return normalized * normalized * (3 - 2 * normalized)


def _trait_axis(value: int) -> float:
    return (value - 50) / 50


class PersonalityInfluence:
    """Applies bounded, explainable personality effects to base utilities."""

    def __init__(
        self, parameters: PersonalityInfluenceParameters | None = None
    ) -> None:
        self.parameters = parameters or PersonalityInfluenceParameters()

    def apply(
        self,
        agent: AgentState,
        evaluations: list[ActionDecisionEvaluation],
        *,
        decision_seed: int,
        total_minutes: float,
        work_available: bool,
    ) -> list[ActionDecisionEvaluation]:
        available_scores = [
            item.base_score
            for item in evaluations
            if item.available and item.base_score is not None
        ]
        if not available_scores:
            return evaluations
        best_base_score = max(available_scores)
        influence_scale = self._survival_scale(agent)
        return [
            self._apply_to_candidate(
                agent,
                evaluation,
                best_base_score=best_base_score,
                influence_scale=influence_scale,
                decision_seed=decision_seed,
                total_minutes=total_minutes,
                work_available=work_available,
            )
            for evaluation in evaluations
        ]

    def _survival_scale(self, agent: AgentState) -> float:
        hunger_pressure = _smoothstep(
            agent.hunger,
            self.parameters.survival_hunger_start,
            self.parameters.survival_hunger_critical,
        )
        energy_pressure = 1.0 - _smoothstep(
            agent.energy,
            self.parameters.survival_energy_critical,
            self.parameters.survival_energy_start,
        )
        return 1.0 - max(hunger_pressure, energy_pressure)

    def _apply_to_candidate(
        self,
        agent: AgentState,
        evaluation: ActionDecisionEvaluation,
        *,
        best_base_score: float,
        influence_scale: float,
        decision_seed: int,
        total_minutes: float,
        work_available: bool,
    ) -> ActionDecisionEvaluation:
        base_score = evaluation.base_score
        if not evaluation.available or base_score is None:
            return evaluation

        raw_effects = self._semantic_effects(
            agent, evaluation.action, work_available=work_available
        )
        gap = best_base_score - base_score
        if gap <= self.parameters.near_choice_margin:
            proximity = 1.0 - gap / self.parameters.near_choice_margin
            impulsivity_strength = max(0.0, (agent.personality.impulsivity - 20) / 80)
            signal = self._impulsivity_signal(
                decision_seed, agent.id, evaluation.action, total_minutes
            )
            raw_effects.append(
                (
                    PersonalityTrait.IMPULSIVITY,
                    signal
                    * impulsivity_strength
                    * self.parameters.impulsivity_max
                    * proximity,
                )
            )

        effects = [
            (trait, effect * influence_scale)
            for trait, effect in raw_effects
            if abs(effect * influence_scale) > 1e-12
        ]
        raw_adjustment = sum(effect for _, effect in effects)
        final_score = _clamp(base_score + raw_adjustment)
        actual_adjustment = final_score - base_score
        if raw_adjustment and actual_adjustment != raw_adjustment:
            ratio = actual_adjustment / raw_adjustment
            effects = [(trait, effect * ratio) for trait, effect in effects]

        modifiers = [
            PersonalityModifier(trait=trait, effect=effect)
            for trait, effect in effects
        ]
        return ActionDecisionEvaluation(
            action=evaluation.action,
            available=True,
            base_score=base_score,
            score=final_score,
            considerations=evaluation.considerations,
            personality_modifiers=modifiers,
            personality_adjustment=actual_adjustment,
            personality_scale=influence_scale,
            target_agent_id=evaluation.target_agent_id,
        )

    def _semantic_effects(
        self, agent: AgentState, action: ActionType, *, work_available: bool
    ) -> list[tuple[PersonalityTrait, float]]:
        responsibility = _trait_axis(agent.personality.responsibility)
        ambition = _trait_axis(agent.personality.ambition)
        sociability = _trait_axis(agent.personality.sociability)
        if action == ActionType.SOCIALIZE:
            return [
                (
                    PersonalityTrait.SOCIABILITY,
                    sociability * self.parameters.social_sociability_max,
                )
            ]
        if action == ActionType.WORK:
            return [
                (
                    PersonalityTrait.RESPONSIBILITY,
                    responsibility * self.parameters.work_responsibility_max,
                ),
                (
                    PersonalityTrait.AMBITION,
                    ambition * self.parameters.work_ambition_max,
                ),
            ]
        if action == ActionType.WANDER and work_available:
            return [
                (
                    PersonalityTrait.RESPONSIBILITY,
                    -responsibility
                    * self.parameters.duty_wander_responsibility_max,
                )
            ]
        if action in {ActionType.EAT, ActionType.BUY_FOOD}:
            need_strength = agent.hunger / 100
            return [
                (
                    PersonalityTrait.RESPONSIBILITY,
                    responsibility
                    * self.parameters.maintenance_responsibility_max
                    * need_strength,
                )
            ]
        if action in {ActionType.REST, ActionType.SLEEP}:
            need_strength = 1.0 - agent.energy / 100
            return [
                (
                    PersonalityTrait.RESPONSIBILITY,
                    responsibility
                    * self.parameters.maintenance_responsibility_max
                    * need_strength,
                )
            ]
        return []

    @staticmethod
    def _impulsivity_signal(
        decision_seed: int,
        agent_id: str,
        action: ActionType,
        total_minutes: float,
    ) -> float:
        value = _stable_seed(
            f"{decision_seed}:{agent_id}:{int(total_minutes)}:{action.value}:impulse"
        )
        return value / (2**64 - 1) * 2 - 1
