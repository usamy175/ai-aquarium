from collections.abc import Callable
from dataclasses import dataclass

from ai_aquarium.domain import ActionType, AgentState, WorldTime

CRITICAL_ENERGY_THRESHOLD = 18.0
NIGHT_SLEEP_ENERGY_THRESHOLD = 65.0
HIGH_HUNGER_THRESHOLD = 78.0
MODERATE_ENERGY_THRESHOLD = 42.0


@dataclass(frozen=True)
class DecisionContext:
    world_time: WorldTime
    food_available: bool
    can_afford_food: bool
    work_available: bool


DecisionPredicate = Callable[[AgentState, DecisionContext], bool]


@dataclass(frozen=True)
class DecisionRule:
    action: ActionType
    predicate: DecisionPredicate


def _energy_is_critical(agent: AgentState, context: DecisionContext) -> bool:
    return agent.energy <= CRITICAL_ENERGY_THRESHOLD


def _needs_night_sleep(agent: AgentState, context: DecisionContext) -> bool:
    hour = context.world_time.hour
    is_night = hour >= 22 or hour < 5
    return is_night and agent.energy <= NIGHT_SLEEP_ENERGY_THRESHOLD


def _is_hungry(agent: AgentState, context: DecisionContext) -> bool:
    return context.food_available and agent.hunger >= HIGH_HUNGER_THRESHOLD


def _needs_to_buy_food(agent: AgentState, context: DecisionContext) -> bool:
    return (
        agent.hunger >= HIGH_HUNGER_THRESHOLD
        and not context.food_available
        and context.can_afford_food
    )


def _needs_rest(agent: AgentState, context: DecisionContext) -> bool:
    return agent.energy <= MODERATE_ENERGY_THRESHOLD


def _should_work(agent: AgentState, context: DecisionContext) -> bool:
    return context.work_available


class RuleBasedDecisionEngine:
    """Small replaceable rule layer; actions remain unaware of selection policy."""

    rules: tuple[DecisionRule, ...] = (
        DecisionRule(ActionType.SLEEP, _energy_is_critical),
        DecisionRule(ActionType.SLEEP, _needs_night_sleep),
        DecisionRule(ActionType.EAT, _is_hungry),
        DecisionRule(ActionType.BUY_FOOD, _needs_to_buy_food),
        DecisionRule(ActionType.REST, _needs_rest),
        DecisionRule(ActionType.WORK, _should_work),
    )

    def select(self, agent: AgentState, context: DecisionContext) -> ActionType:
        for rule in self.rules:
            if rule.predicate(agent, context):
                return rule.action
        return ActionType.WANDER
