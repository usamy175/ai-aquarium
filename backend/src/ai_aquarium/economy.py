from dataclasses import dataclass
from math import floor

from ai_aquarium.clock import MINUTES_PER_DAY
from ai_aquarium.domain import AgentState, EventType
from ai_aquarium.resources import AgentResourceService

ECONOMY_VERSION = 1


@dataclass(frozen=True)
class HousingProfile:
    cost_cents: int
    comfort: float


HOUSING_PROFILES: dict[str, HousingProfile] = {
    "home-1": HousingProfile(cost_cents=400, comfort=60.0),
    "home-2": HousingProfile(cost_cents=500, comfort=68.0),
    "home-3": HousingProfile(cost_cents=600, comfort=76.0),
    "home-4": HousingProfile(cost_cents=450, comfort=64.0),
    "home-5": HousingProfile(cost_cents=300, comfort=52.0),
}


@dataclass(frozen=True)
class EconomyParameters:
    period_days: int = 7
    basic_expense_cents: int = 250
    reserve_low_days: float = 14.0


@dataclass(frozen=True)
class EconomyEvent:
    event_type: EventType
    metadata: dict[str, str | int | float | bool | None]
    importance: int


def sleep_comfort_multiplier(comfort: float) -> float:
    """Return a deliberately small recovery adjustment around the neutral baseline."""

    bounded = max(0.0, min(100.0, comfort))
    return 0.96 + 0.08 * bounded / 100.0


class PersonalEconomySystem:
    """Owns periodic accounting and reserve transitions, never action selection."""

    def __init__(
        self,
        resources: AgentResourceService,
        parameters: EconomyParameters | None = None,
    ) -> None:
        self.resources = resources
        self.parameters = parameters or EconomyParameters()

    def migrate(self, agent: AgentState, world_minutes: float) -> bool:
        if agent.economy_version >= ECONOMY_VERSION:
            return False
        profile = HOUSING_PROFILES[agent.home_id]
        agent.housing_cost_cents = profile.cost_cents
        agent.housing_comfort = profile.comfort
        agent.basic_expense_cents = self.parameters.basic_expense_cents
        agent.recurring_expense_period_days = self.parameters.period_days
        agent.economy_started_at = world_minutes
        agent.last_recurring_expense_period = 0
        agent.financial_reserve_low = (
            agent.financial_reserve_days <= self.parameters.reserve_low_days
        )
        agent.economy_version = ECONOMY_VERSION
        return True

    def advance(self, agent: AgentState, world_minutes: float) -> list[EconomyEvent]:
        period_minutes = agent.recurring_expense_period_days * MINUTES_PER_DAY
        elapsed = max(0.0, world_minutes - agent.economy_started_at)
        due_period = floor(elapsed / period_minutes)
        events: list[EconomyEvent] = []
        while agent.last_recurring_expense_period < due_period:
            period = agent.last_recurring_expense_period + 1
            transaction = self.resources.pay_recurring_expense(
                agent,
                housing_cost_cents=agent.housing_cost_cents,
                basic_expense_cents=agent.basic_expense_cents,
                protected_balance_cents=self.resources.policy.package_price_cents,
            )
            agent.last_recurring_expense_period = period
            metadata: dict[str, str | int | float | bool | None] = {
                "agent_name": agent.name,
                "expense_period": period,
                "period_days": agent.recurring_expense_period_days,
                "housing_cost_cents": transaction.housing_cost_cents,
                "basic_expense_cents": transaction.basic_expense_cents,
                "total_cost_cents": transaction.total_cost_cents,
                "money_before_cents": transaction.money_before_cents,
                "money_after_cents": transaction.money_after_cents,
                "protected_balance_cents": transaction.protected_balance_cents,
                "missed_reason": transaction.missed_reason,
            }
            events.append(
                EconomyEvent(
                    event_type=(
                        EventType.RECURRING_EXPENSE_PAID
                        if transaction.applied
                        else EventType.RECURRING_EXPENSE_MISSED
                    ),
                    metadata=metadata,
                    importance=44 if transaction.applied else 58,
                )
            )
        events.extend(self.observe_reserve(agent))
        return events

    def observe_reserve(self, agent: AgentState) -> list[EconomyEvent]:
        is_low = agent.financial_reserve_days <= self.parameters.reserve_low_days
        was_low = agent.financial_reserve_low
        agent.financial_reserve_low = is_low
        if not is_low or was_low:
            return []
        return [
            EconomyEvent(
                event_type=EventType.FINANCIAL_RESERVE_LOW,
                metadata={
                    "agent_name": agent.name,
                    "reserve_days": agent.financial_reserve_days,
                    "threshold_days": self.parameters.reserve_low_days,
                    "money_cents": agent.money_cents,
                    "recurring_expense_cents": agent.recurring_expense_cents,
                },
                importance=48,
            )
        ]
