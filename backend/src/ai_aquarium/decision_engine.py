from dataclasses import dataclass
from typing import Protocol

from ai_aquarium.domain import (
    ActionDecisionEvaluation,
    ActionType,
    AgentState,
    DecisionConsideration,
    DecisionEvaluation,
    DecisionUnavailableReason,
    WorldTime,
)
from ai_aquarium.goal_influence import GoalInfluence
from ai_aquarium.mood_influence import MoodInfluence
from ai_aquarium.personality import PersonalityInfluence


@dataclass(frozen=True)
class UtilityParameters:
    hunger_low: float = 25.0
    hunger_high: float = 95.0
    rest_fatigue_low: float = 20.0
    rest_fatigue_high: float = 75.0
    sleep_fatigue_low: float = 20.0
    sleep_fatigue_high: float = 90.0
    night_drowsiness_low: float = 15.0
    night_drowsiness_high: float = 50.0
    critical_fatigue_low: float = 70.0
    critical_fatigue_high: float = 90.0
    work_energy_low: float = 25.0
    work_energy_high: float = 75.0
    financial_target_cents: int = 7_200
    financial_target_reserve_days: float = 85.0
    wander_baseline: float = 0.2


@dataclass(frozen=True)
class DecisionContext:
    world_time: WorldTime
    food_available: bool
    can_afford_food: bool
    work_available: bool
    work_urgency: float
    food_package_price_cents: int
    financial_reserve_days: float | None = None
    decision_seed: int = 0
    social_target_id: str | None = None
    social_opportunity_score: float = 0.0
    social_distance_score: float = 0.0
    social_affinity_score: float = 0.0
    social_novelty_score: float = 0.0


class UtilityCandidate(Protocol):
    action: ActionType

    def evaluate(
        self,
        agent: AgentState,
        context: DecisionContext,
        parameters: UtilityParameters,
    ) -> ActionDecisionEvaluation: ...


def clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def smoothstep(value: float, low: float, high: float) -> float:
    if high <= low:
        raise ValueError("smoothstep high must be greater than low")
    normalized = clamp((value - low) / (high - low))
    return normalized * normalized * (3 - 2 * normalized)


def consideration(name: str, score: float, weight: float) -> DecisionConsideration:
    return DecisionConsideration(name=name, score=clamp(score), weight=weight)


def available_evaluation(
    action: ActionType,
    considerations: list[DecisionConsideration],
    *,
    target_agent_id: str | None = None,
) -> ActionDecisionEvaluation:
    total_weight = sum(item.weight for item in considerations)
    score = sum(item.score * item.weight for item in considerations) / total_weight
    return ActionDecisionEvaluation(
        action=action,
        available=True,
        base_score=clamp(score),
        score=clamp(score),
        considerations=considerations,
        personality_scale=1.0,
        target_agent_id=target_agent_id,
    )


def unavailable_evaluation(
    action: ActionType, reason: DecisionUnavailableReason
) -> ActionDecisionEvaluation:
    return ActionDecisionEvaluation(
        action=action,
        available=False,
        unavailable_reason=reason,
    )


def hunger_urgency(agent: AgentState, parameters: UtilityParameters) -> float:
    return smoothstep(agent.hunger, parameters.hunger_low, parameters.hunger_high)


def fatigue(agent: AgentState) -> float:
    return 100.0 - agent.energy


def rest_urgency(agent: AgentState, parameters: UtilityParameters) -> float:
    return smoothstep(
        fatigue(agent), parameters.rest_fatigue_low, parameters.rest_fatigue_high
    )


def sleep_urgency(
    agent: AgentState, context: DecisionContext, parameters: UtilityParameters
) -> float:
    tiredness = fatigue(agent)
    physical = smoothstep(
        tiredness, parameters.sleep_fatigue_low, parameters.sleep_fatigue_high
    )
    is_night = context.world_time.hour >= 22 or context.world_time.hour < 5
    circadian = (
        smoothstep(
            tiredness,
            parameters.night_drowsiness_low,
            parameters.night_drowsiness_high,
        )
        if is_night
        else 0.0
    )
    return 0.6 * physical + 0.4 * circadian


class EatCandidate:
    action = ActionType.EAT

    def evaluate(
        self,
        agent: AgentState,
        context: DecisionContext,
        parameters: UtilityParameters,
    ) -> ActionDecisionEvaluation:
        if not context.food_available:
            return unavailable_evaluation(self.action, DecisionUnavailableReason.NO_FOOD)
        return available_evaluation(
            self.action,
            [
                consideration("hunger", hunger_urgency(agent, parameters), 0.8),
                consideration("energy_readiness", agent.energy / 100, 0.2),
            ],
        )


class BuyFoodCandidate:
    action = ActionType.BUY_FOOD

    def evaluate(
        self,
        agent: AgentState,
        context: DecisionContext,
        parameters: UtilityParameters,
    ) -> ActionDecisionEvaluation:
        if context.food_available:
            return unavailable_evaluation(
                self.action, DecisionUnavailableReason.FOOD_ALREADY_AVAILABLE
            )
        if not context.can_afford_food:
            return unavailable_evaluation(
                self.action, DecisionUnavailableReason.INSUFFICIENT_FUNDS
            )
        affordability = clamp(
            agent.money_cents / max(1, context.food_package_price_cents)
        )
        return available_evaluation(
            self.action,
            [
                consideration("hunger", hunger_urgency(agent, parameters), 0.75),
                consideration("stock_shortage", 1.0, 0.1),
                consideration("affordability", affordability, 0.15),
            ],
        )


class RestCandidate:
    action = ActionType.REST

    def evaluate(
        self,
        agent: AgentState,
        context: DecisionContext,
        parameters: UtilityParameters,
    ) -> ActionDecisionEvaluation:
        is_night = context.world_time.hour >= 22 or context.world_time.hour < 5
        return available_evaluation(
            self.action,
            [
                consideration("fatigue", rest_urgency(agent, parameters), 0.85),
                consideration("daytime_fit", 0.3 if is_night else 0.9, 0.15),
            ],
        )


class SleepCandidate:
    action = ActionType.SLEEP

    def evaluate(
        self,
        agent: AgentState,
        context: DecisionContext,
        parameters: UtilityParameters,
    ) -> ActionDecisionEvaluation:
        tiredness = fatigue(agent)
        is_night = context.world_time.hour >= 22 or context.world_time.hour < 5
        physical_fatigue = smoothstep(
            tiredness,
            parameters.sleep_fatigue_low,
            parameters.sleep_fatigue_high,
        )
        circadian_pressure = (
            smoothstep(
                tiredness,
                parameters.night_drowsiness_low,
                parameters.night_drowsiness_high,
            )
            if is_night
            else 0.0
        )
        critical_pressure = smoothstep(
            tiredness,
            parameters.critical_fatigue_low,
            parameters.critical_fatigue_high,
        )
        return available_evaluation(
            self.action,
            [
                consideration(
                    "physical_fatigue",
                    physical_fatigue,
                    0.45,
                ),
                consideration(
                    "sleep_pressure",
                    max(circadian_pressure, critical_pressure),
                    0.55,
                ),
            ],
        )


class WorkCandidate:
    action = ActionType.WORK

    def evaluate(
        self,
        agent: AgentState,
        context: DecisionContext,
        parameters: UtilityParameters,
    ) -> ActionDecisionEvaluation:
        if not context.work_available:
            return unavailable_evaluation(
                self.action, DecisionUnavailableReason.OUTSIDE_WORK_WINDOW
            )
        energy_readiness = smoothstep(
            agent.energy, parameters.work_energy_low, parameters.work_energy_high
        )
        hunger_readiness = 1.0 - 0.7 * hunger_urgency(agent, parameters)
        financial_need = (
            1.0
            - clamp(
                context.financial_reserve_days
                / parameters.financial_target_reserve_days
            )
            if context.financial_reserve_days is not None
            else 1.0
            - clamp(agent.money_cents / max(1, parameters.financial_target_cents))
        )
        financial_motivation = 0.25 + 0.75 * financial_need
        return available_evaluation(
            self.action,
            [
                consideration("schedule", context.work_urgency, 0.35),
                consideration("energy_readiness", energy_readiness, 0.25),
                consideration("hunger_readiness", hunger_readiness, 0.15),
                consideration("financial_need", financial_motivation, 0.25),
            ],
        )


class SocializeCandidate:
    action = ActionType.SOCIALIZE

    def evaluate(
        self,
        agent: AgentState,
        context: DecisionContext,
        parameters: UtilityParameters,
    ) -> ActionDecisionEvaluation:
        if context.social_target_id is None:
            return unavailable_evaluation(
                self.action, DecisionUnavailableReason.NO_SOCIAL_PARTNER
            )
        strongest_need = max(
            hunger_urgency(agent, parameters),
            sleep_urgency(agent, context, parameters),
        )
        energy_readiness = smoothstep(agent.energy, 30.0, 70.0)
        return available_evaluation(
            self.action,
            [
                consideration(
                    "social_opportunity", context.social_opportunity_score, 0.35
                ),
                consideration("social_distance", context.social_distance_score, 0.10),
                consideration("social_affinity", context.social_affinity_score, 0.10),
                consideration("social_novelty", context.social_novelty_score, 0.10),
                consideration("needs_calm", 1.0 - strongest_need, 0.20),
                consideration("energy_readiness", energy_readiness, 0.15),
            ],
            target_agent_id=context.social_target_id,
        )


class WanderCandidate:
    action = ActionType.WANDER

    def evaluate(
        self,
        agent: AgentState,
        context: DecisionContext,
        parameters: UtilityParameters,
    ) -> ActionDecisionEvaluation:
        strongest_need = max(
            hunger_urgency(agent, parameters),
            rest_urgency(agent, parameters),
            sleep_urgency(agent, context, parameters),
        )
        is_night = context.world_time.hour >= 22 or context.world_time.hour < 5
        return available_evaluation(
            self.action,
            [
                consideration("needs_calm", 1.0 - strongest_need, 0.65),
                consideration(
                    "schedule_free",
                    0.0 if context.work_available else (0.2 if is_night else 1.0),
                    0.3,
                ),
                consideration("fallback", parameters.wander_baseline, 0.05),
            ],
        )


class UtilityDecisionEngine:
    """Scores available action candidates without executing or mutating them."""

    def __init__(self, parameters: UtilityParameters | None = None) -> None:
        self.parameters = parameters or UtilityParameters()
        self.personality_influence = PersonalityInfluence()
        self.mood_influence = MoodInfluence()
        self.goal_influence = GoalInfluence()
        self.candidates: tuple[UtilityCandidate, ...] = (
            SleepCandidate(),
            EatCandidate(),
            BuyFoodCandidate(),
            RestCandidate(),
            WorkCandidate(),
            SocializeCandidate(),
            WanderCandidate(),
        )

    def evaluate(
        self, agent: AgentState, context: DecisionContext
    ) -> DecisionEvaluation:
        base_evaluations = [
            candidate.evaluate(agent, context, self.parameters)
            for candidate in self.candidates
        ]
        personality_evaluations = self.personality_influence.apply(
            agent,
            base_evaluations,
            decision_seed=context.decision_seed,
            total_minutes=context.world_time.total_minutes,
            work_available=context.work_available,
        )
        mood_evaluations = self.mood_influence.apply(agent, personality_evaluations)
        evaluations = self.goal_influence.apply(agent, mood_evaluations)
        available = [evaluation for evaluation in evaluations if evaluation.available]
        if not available:
            raise RuntimeError("Utility AI has no available action candidate")
        chosen = available[0]
        chosen_score = chosen.score
        if chosen_score is None:
            raise RuntimeError("available Utility AI candidate has no score")
        for evaluation in available[1:]:
            if evaluation.score is not None and evaluation.score > chosen_score:
                chosen = evaluation
                chosen_score = evaluation.score
        return DecisionEvaluation(
            evaluated_at=context.world_time.total_minutes,
            actions=evaluations,
            chosen_action=chosen.action,
        )

    def select(self, agent: AgentState, context: DecisionContext) -> ActionType:
        return self.evaluate(agent, context).chosen_action
