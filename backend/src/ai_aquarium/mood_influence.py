from dataclasses import dataclass

from ai_aquarium.domain import ActionDecisionEvaluation, ActionType, AgentState


@dataclass(frozen=True)
class MoodInfluenceParameters:
    neutral_deadband: float = 5.0
    social_max: float = 0.05
    wander_max: float = 0.02
    negative_rest_max: float = 0.03
    survival_hunger_start: float = 75.0
    survival_hunger_critical: float = 95.0
    survival_energy_start: float = 25.0
    survival_energy_critical: float = 10.0


class MoodInfluence:
    """Adds bounded emotional context after base and personality scoring."""

    def __init__(self, parameters: MoodInfluenceParameters | None = None) -> None:
        self.parameters = parameters or MoodInfluenceParameters()

    def apply(
        self,
        agent: AgentState,
        evaluations: list[ActionDecisionEvaluation],
    ) -> list[ActionDecisionEvaluation]:
        scale = self._survival_scale(agent)
        return [self._apply_to_candidate(agent, item, scale) for item in evaluations]

    def _apply_to_candidate(
        self,
        agent: AgentState,
        evaluation: ActionDecisionEvaluation,
        scale: float,
    ) -> ActionDecisionEvaluation:
        if not evaluation.available or evaluation.score is None:
            return evaluation
        axis = self._mood_axis(agent.mood)
        raw = self._semantic_effect(evaluation.action, axis) * scale
        final_score = _clamp(evaluation.score + raw)
        adjustment = final_score - evaluation.score
        return evaluation.model_copy(
            update={
                "score": final_score,
                "mood_adjustment": adjustment,
                "mood_scale": scale,
            }
        )

    def _mood_axis(self, mood: float) -> float:
        magnitude = abs(mood)
        if magnitude <= self.parameters.neutral_deadband:
            return 0.0
        normalized = (magnitude - self.parameters.neutral_deadband) / (
            100.0 - self.parameters.neutral_deadband
        )
        return normalized if mood > 0 else -normalized

    def _semantic_effect(self, action: ActionType, axis: float) -> float:
        if action == ActionType.SOCIALIZE:
            return axis * self.parameters.social_max
        if action == ActionType.WANDER:
            return axis * self.parameters.wander_max
        if action == ActionType.REST and axis < 0:
            return -axis * self.parameters.negative_rest_max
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
