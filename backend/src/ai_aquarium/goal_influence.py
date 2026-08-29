from dataclasses import dataclass

from ai_aquarium.domain import (
    ActionDecisionEvaluation,
    ActionType,
    AgentState,
    PersonalGoalStatus,
    PersonalGoalType,
)


@dataclass(frozen=True)
class GoalInfluenceParameters:
    savings_work_max: float = 0.06
    savings_wander_max: float = 0.02
    connection_social_max: float = 0.055
    stability_work_max: float = 0.055
    wellbeing_maintenance_max: float = 0.04
    exploration_social_max: float = 0.045
    survival_hunger_start: float = 75.0
    survival_hunger_critical: float = 95.0
    survival_energy_start: float = 25.0
    survival_energy_critical: float = 10.0


class GoalInfluence:
    """Adds a bounded active-goal priority after personality and mood."""

    def __init__(self, parameters: GoalInfluenceParameters | None = None) -> None:
        self.parameters = parameters or GoalInfluenceParameters()

    def apply(
        self,
        agent: AgentState,
        evaluations: list[ActionDecisionEvaluation],
    ) -> list[ActionDecisionEvaluation]:
        goal = agent.personal_goal
        if goal is None or goal.status != PersonalGoalStatus.ACTIVE:
            return evaluations
        scale = self._survival_scale(agent)
        return [
            self._apply_to_candidate(agent, item, goal.type, scale)
            for item in evaluations
        ]

    def _apply_to_candidate(
        self,
        agent: AgentState,
        evaluation: ActionDecisionEvaluation,
        goal_type: PersonalGoalType,
        scale: float,
    ) -> ActionDecisionEvaluation:
        if not evaluation.available or evaluation.score is None:
            return evaluation
        raw = self._semantic_effect(agent, evaluation.action, goal_type) * scale
        final_score = _clamp(evaluation.score + raw)
        adjustment = final_score - evaluation.score
        return evaluation.model_copy(
            update={
                "score": final_score,
                "goal_adjustment": adjustment,
                "goal_scale": scale,
            }
        )

    def _semantic_effect(
        self,
        agent: AgentState,
        action: ActionType,
        goal_type: PersonalGoalType,
    ) -> float:
        if goal_type == PersonalGoalType.BUILD_SAVINGS:
            if action == ActionType.WORK:
                return self.parameters.savings_work_max
            if action == ActionType.WANDER:
                return -self.parameters.savings_wander_max
        if (
            goal_type == PersonalGoalType.SOCIAL_CONNECTION
            and action == ActionType.SOCIALIZE
        ):
            return self.parameters.connection_social_max
        if (
            goal_type == PersonalGoalType.WORK_STABILITY
            and action == ActionType.WORK
        ):
            return self.parameters.stability_work_max
        if goal_type == PersonalGoalType.PERSONAL_WELLBEING:
            if action in {ActionType.EAT, ActionType.BUY_FOOD}:
                return self.parameters.wellbeing_maintenance_max * agent.hunger / 100
            if action in {ActionType.REST, ActionType.SLEEP}:
                return (
                    self.parameters.wellbeing_maintenance_max
                    * (100.0 - agent.energy)
                    / 100
                )
        if (
            goal_type == PersonalGoalType.EXPLORE_SOCIAL_NETWORK
            and action == ActionType.SOCIALIZE
        ):
            return self.parameters.exploration_social_max
        return 0.0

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


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _smoothstep(value: float, low: float, high: float) -> float:
    normalized = _clamp((value - low) / (high - low))
    return normalized * normalized * (3 - 2 * normalized)
