from dataclasses import dataclass
from math import floor

from ai_aquarium.clock import MINUTES_PER_DAY
from ai_aquarium.domain import (
    AgentState,
    EventType,
    HousingDecision,
    HousingEvaluation,
    PersonalGoalStatus,
    PersonalGoalType,
)
from ai_aquarium.resources import AgentResourceService

ECONOMY_VERSION = 2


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

HOUSING_PROFILE_ORDER = tuple(
    sorted(
        HOUSING_PROFILES,
        key=lambda home_id: (
            HOUSING_PROFILES[home_id].comfort,
            HOUSING_PROFILES[home_id].cost_cents,
            home_id,
        ),
    )
)


@dataclass(frozen=True)
class EconomyParameters:
    period_days: int = 7
    basic_expense_cents: int = 250
    reserve_low_days: float = 14.0
    housing_evaluation_period_days: int = 7
    moving_cost_cents: int = 500
    move_cooldown_days: int = 42
    upgrade_stable_periods: int = 3
    downgrade_pressure_periods: int = 2
    stable_reserve_days: float = 42.0
    pressure_reserve_days: float = 28.0
    upgrade_reserve_days: float = 90.0
    upgrade_projected_reserve_days: float = 84.0
    upgrade_coverage_ratio: float = 1.05
    savings_goal_extra_stable_periods: int = 1
    savings_goal_extra_reserve_days: float = 21.0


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
        if agent.economy_version < 1:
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
        agent.housing_mobility_started_at = world_minutes
        agent.last_housing_evaluation_period = 0
        agent.housing_stable_periods = 0
        agent.housing_pressure_periods = 0
        agent.housing_evaluation_income_baseline_cents = agent.total_income_cents
        agent.housing_evaluation_food_expense_baseline_cents = (
            agent.total_food_expense_cents
        )
        agent.housing_evaluation_recurring_expense_baseline_cents = (
            agent.total_recurring_expense_cents
        )
        agent.housing_evaluation_missed_baseline = (
            agent.missed_recurring_expense_count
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

    def evaluate_housing(
        self,
        agent: AgentState,
        world_minutes: float,
    ) -> list[EconomyEvent]:
        """Evaluate one due residential period and apply at most one planned move."""

        period_minutes = (
            self.parameters.housing_evaluation_period_days * MINUTES_PER_DAY
        )
        elapsed = max(0.0, world_minutes - agent.housing_mobility_started_at)
        due_period = floor(elapsed / period_minutes)
        if due_period <= agent.last_housing_evaluation_period:
            return []

        recent_income = max(
            0,
            agent.total_income_cents
            - agent.housing_evaluation_income_baseline_cents,
        )
        recent_expense = max(
            0,
            agent.total_food_expense_cents
            - agent.housing_evaluation_food_expense_baseline_cents,
        ) + max(
            0,
            agent.total_recurring_expense_cents
            - agent.housing_evaluation_recurring_expense_baseline_cents,
        )
        recent_misses = max(
            0,
            agent.missed_recurring_expense_count
            - agent.housing_evaluation_missed_baseline,
        )
        current_cost = agent.recurring_expense_cents
        operating_surplus = recent_income - recent_expense
        current_coverage = self._coverage_ratio(recent_income, recent_expense)
        reserve_before = agent.financial_reserve_days

        stable_now = (
            recent_misses == 0
            and operating_surplus >= 0
            and current_coverage >= 1.0
            and reserve_before >= self.parameters.stable_reserve_days
        )
        pressure_now = (
            recent_misses > 0
            or reserve_before <= self.parameters.pressure_reserve_days
            or (
                operating_surplus < 0
                and reserve_before < self.parameters.stable_reserve_days
            )
        )
        agent.housing_stable_periods = (
            agent.housing_stable_periods + 1 if stable_now else 0
        )
        agent.housing_pressure_periods = (
            agent.housing_pressure_periods + 1 if pressure_now else 0
        )
        agent.last_housing_evaluation_period = due_period
        agent.housing_evaluation_income_baseline_cents = agent.total_income_cents
        agent.housing_evaluation_food_expense_baseline_cents = (
            agent.total_food_expense_cents
        )
        agent.housing_evaluation_recurring_expense_baseline_cents = (
            agent.total_recurring_expense_cents
        )
        agent.housing_evaluation_missed_baseline = (
            agent.missed_recurring_expense_count
        )

        home_index = HOUSING_PROFILE_ORDER.index(agent.home_id)
        cheaper_home = (
            HOUSING_PROFILE_ORDER[home_index - 1] if home_index > 0 else None
        )
        better_home = (
            HOUSING_PROFILE_ORDER[home_index + 1]
            if home_index + 1 < len(HOUSING_PROFILE_ORDER)
            else None
        )
        cooldown_until = self._cooldown_until(agent)
        active_goal = agent.personal_goal
        savings_goal_active = (
            active_goal is not None
            and active_goal.status == PersonalGoalStatus.ACTIVE
            and active_goal.type == PersonalGoalType.BUILD_SAVINGS
        )

        decision = HousingDecision.STAY
        candidate_home: str | None = None
        reasons: list[str] = []
        projected_cost = current_cost
        projected_expense = recent_expense
        projected_surplus = operating_surplus
        projected_coverage = current_coverage
        money_after_move = agent.money_cents
        reserve_after = reserve_before

        if agent.hunger >= 95 or agent.energy <= 10:
            reasons.append("CRITICAL_SURVIVAL_NEED")
        elif world_minutes < cooldown_until:
            reasons.append("MOVE_COOLDOWN_ACTIVE")
        elif (
            cheaper_home is not None
            and agent.housing_pressure_periods
            >= self.parameters.downgrade_pressure_periods
        ):
            candidate_home = cheaper_home
            candidate = HOUSING_PROFILES[candidate_home]
            projected_cost = candidate.cost_cents + agent.basic_expense_cents
            projected_expense = max(0, recent_expense + projected_cost - current_cost)
            projected_surplus = recent_income - projected_expense
            projected_coverage = self._coverage_ratio(
                recent_income, projected_expense
            )
            money_after_move = max(
                0, agent.money_cents - self.parameters.moving_cost_cents
            )
            reserve_after = self._reserve_days(
                money_after_move,
                projected_cost,
                agent.recurring_expense_period_days,
            )
            if self._can_pay_move(agent):
                decision = HousingDecision.DOWNGRADE
                reasons.append("PERSISTENT_FINANCIAL_PRESSURE")
                if recent_misses:
                    reasons.append("RECENT_EXPENSE_MISSED")
                if reserve_before <= self.parameters.pressure_reserve_days:
                    reasons.append("LOW_RESERVE_COVERAGE")
                if operating_surplus < 0:
                    reasons.append("RECENT_OPERATING_DEFICIT")
            else:
                reasons.append("MOVING_COST_WOULD_BREACH_SURVIVAL_RESERVE")
        elif pressure_now:
            reasons.append(
                "PERSISTENT_PRESSURE_NOT_YET_ESTABLISHED"
                if cheaper_home is not None
                else "LOWEST_COST_PROFILE"
            )
        elif better_home is not None:
            candidate_home = better_home
            candidate = HOUSING_PROFILES[candidate_home]
            projected_cost = candidate.cost_cents + agent.basic_expense_cents
            projected_expense = max(0, recent_expense + projected_cost - current_cost)
            projected_surplus = recent_income - projected_expense
            projected_coverage = self._coverage_ratio(
                recent_income, projected_expense
            )
            money_after_move = max(
                0, agent.money_cents - self.parameters.moving_cost_cents
            )
            reserve_after = self._reserve_days(
                money_after_move,
                projected_cost,
                agent.recurring_expense_period_days,
            )
            required_stable = self.parameters.upgrade_stable_periods
            required_reserve = self.parameters.upgrade_projected_reserve_days
            if savings_goal_active:
                required_stable += self.parameters.savings_goal_extra_stable_periods
                required_reserve += self.parameters.savings_goal_extra_reserve_days
                reasons.append("ACTIVE_SAVINGS_GOAL_CAUTION")
            upgrade_checks = {
                "INSUFFICIENT_STABILITY_HISTORY": (
                    agent.housing_stable_periods < required_stable
                ),
                "CURRENT_RESERVE_BELOW_UPGRADE_MINIMUM": (
                    reserve_before < self.parameters.upgrade_reserve_days
                ),
                "PROJECTED_RESERVE_TOO_LOW": reserve_after < required_reserve,
                "PROJECTED_COST_NOT_SUSTAINABLE": (
                    projected_coverage < self.parameters.upgrade_coverage_ratio
                    or projected_surplus < 0
                ),
                "MOVING_COST_WOULD_BREACH_SURVIVAL_RESERVE": (
                    not self._can_pay_move(agent)
                ),
            }
            failed = [code for code, condition in upgrade_checks.items() if condition]
            if failed:
                reasons.extend(failed)
            else:
                decision = HousingDecision.UPGRADE
                reasons.append("SUSTAINABLE_COMFORT_UPGRADE")
        else:
            reasons.append("HIGHEST_COMFORT_PROFILE")

        if decision == HousingDecision.STAY and not reasons:
            reasons.append("CURRENT_HOME_REMAINS_COHERENT")
        if (
            decision == HousingDecision.STAY
            and cheaper_home is None
            and pressure_now
            and "LOWEST_COST_PROFILE" not in reasons
        ):
            reasons.append("LOWEST_COST_PROFILE")

        current_home = agent.home_id
        moving_cost = self.parameters.moving_cost_cents
        qualifying_stable_periods = agent.housing_stable_periods
        qualifying_pressure_periods = agent.housing_pressure_periods
        if decision != HousingDecision.STAY:
            transaction = self.resources.pay_moving_cost(
                agent,
                moving_cost_cents=moving_cost,
                protected_balance_cents=self.resources.policy.package_price_cents,
            )
            if not transaction.applied or candidate_home is None:
                raise RuntimeError("prevalidated residential move could not be applied")
            new_profile = HOUSING_PROFILES[candidate_home]
            agent.home_id = candidate_home
            agent.housing_cost_cents = new_profile.cost_cents
            agent.housing_comfort = new_profile.comfort
            agent.home_change_count += 1
            agent.housing_stable_periods = 0
            agent.housing_pressure_periods = 0
            money_after_move = transaction.money_after_cents
            reserve_after = agent.financial_reserve_days
            cooldown_until = (
                world_minutes + self.parameters.move_cooldown_days * MINUTES_PER_DAY
            )

        evaluation = HousingEvaluation(
            evaluated_at=world_minutes,
            evaluation_period=due_period,
            decision=decision,
            current_home_id=current_home,
            candidate_home_id=candidate_home,
            reason_codes=reasons,
            recent_income_cents=recent_income,
            recent_expense_cents=recent_expense,
            recent_missed_expense_count=recent_misses,
            current_recurring_cost_cents=current_cost,
            projected_recurring_cost_cents=projected_cost,
            expected_expense_change_cents=projected_cost - current_cost,
            projected_surplus_cents=projected_surplus,
            projected_coverage_ratio=projected_coverage,
            reserve_before_days=reserve_before,
            reserve_after_days=reserve_after,
            money_before_cents=(
                agent.money_cents + moving_cost
                if decision != HousingDecision.STAY
                else agent.money_cents
            ),
            money_after_moving_cost_cents=money_after_move,
            moving_cost_cents=moving_cost,
            stable_periods=qualifying_stable_periods,
            pressure_periods=qualifying_pressure_periods,
            cooldown_until=cooldown_until,
            active_goal_type=active_goal.type if active_goal is not None else None,
        )
        agent.last_housing_evaluation = evaluation
        if decision == HousingDecision.STAY:
            return []
        agent.last_home_change = evaluation
        old_profile = HOUSING_PROFILES[current_home]
        new_profile = HOUSING_PROFILES[agent.home_id]
        return [
            EconomyEvent(
                event_type=EventType.HOME_CHANGED,
                metadata={
                    "agent_name": agent.name,
                    "direction": decision.value,
                    "previous_home_id": current_home,
                    "new_home_id": agent.home_id,
                    "previous_housing_cost_cents": old_profile.cost_cents,
                    "new_housing_cost_cents": new_profile.cost_cents,
                    "previous_comfort": old_profile.comfort,
                    "new_comfort": new_profile.comfort,
                    "moving_cost_cents": moving_cost,
                    "expected_expense_change_cents": projected_cost - current_cost,
                    "reserve_before_days": reserve_before,
                    "reserve_after_days": reserve_after,
                    "projected_coverage_ratio": projected_coverage,
                    "reason": reasons[-1],
                    "home_change_count": agent.home_change_count,
                    "evaluation_period": due_period,
                },
                importance=66,
            )
        ]

    def _can_pay_move(self, agent: AgentState) -> bool:
        return (
            agent.money_cents - self.parameters.moving_cost_cents
            >= self.resources.policy.package_price_cents
        )

    def _cooldown_until(self, agent: AgentState) -> float:
        if agent.last_home_change is None:
            return 0.0
        return (
            agent.last_home_change.evaluated_at
            + self.parameters.move_cooldown_days * MINUTES_PER_DAY
        )

    @staticmethod
    def _coverage_ratio(income_cents: int, expense_cents: int) -> float:
        if expense_cents <= 0:
            return 99.0 if income_cents > 0 else 1.0
        return round(income_cents / expense_cents, 4)

    @staticmethod
    def _reserve_days(
        money_cents: int,
        recurring_cost_cents: int,
        period_days: int,
    ) -> float:
        if recurring_cost_cents <= 0:
            return 3650.0
        return round(
            min(3650.0, money_cents * period_days / recurring_cost_cents),
            2,
        )
