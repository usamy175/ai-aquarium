from pathlib import Path

import pytest

from ai_aquarium.actions import ACTION_SPECS, ActionExecutor
from ai_aquarium.clock import MINUTES_PER_DAY
from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import ActionType, AgentState, EventType, WorldTime
from ai_aquarium.economy import (
    EconomyParameters,
    PersonalEconomySystem,
    sleep_comfort_multiplier,
)
from ai_aquarium.employment import EmploymentService, WorkPolicy
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.resources import AgentResourceService, FoodMarketPolicy
from ai_aquarium.simulation import SimulationEngine
from ai_aquarium.world import create_agents, create_locations


def resource_service() -> AgentResourceService:
    return AgentResourceService(
        FoodMarketPolicy(
            unit_price_cents=1_200,
            purchase_units=3,
            hunger_recovery_per_unit=70,
            low_money_threshold_cents=2_000,
            low_food_threshold_units=0,
        )
    )


def economy() -> PersonalEconomySystem:
    return PersonalEconomySystem(
        resource_service(),
        EconomyParameters(period_days=7, basic_expense_cents=250, reserve_low_days=14),
    )


def resident(*, home_id: str = "home-1", money_cents: int = 7_200) -> AgentState:
    return AgentState(
        id=f"agent-{home_id}",
        name="Economia",
        age=30,
        x=100,
        y=100,
        target_x=100,
        target_y=100,
        speed=25,
        color="#fff",
        activity="Passeando",
        home_id=home_id,
        hunger=20,
        energy=80,
        money_cents=money_cents,
    )


def work_context(*, reserve_days: float, hunger: float = 20) -> tuple[AgentState, DecisionContext]:
    agent = resident()
    agent.hunger = hunger
    agent.energy = 85
    agent.food_units = 1
    return agent, DecisionContext(
        world_time=WorldTime(day=2, hour=9, minute=0, total_minutes=1_980),
        food_available=True,
        can_afford_food=True,
        work_available=True,
        work_urgency=0.8,
        food_package_price_cents=3_600,
        financial_reserve_days=reserve_days,
    )


def test_housing_migration_and_derived_accounting_are_explicit() -> None:
    agent = resident(home_id="home-3")

    assert economy().migrate(agent, world_minutes=360) is True

    assert agent.housing_cost_cents == 600
    assert agent.basic_expense_cents == 250
    assert agent.recurring_expense_cents == 850
    assert agent.housing_comfort == 76
    assert agent.net_worth_cents == agent.money_cents
    assert agent.total_expense_cents == 0
    assert agent.financial_reserve_days == pytest.approx(59.29)


def test_same_income_with_different_housing_costs_diverges_legitimately() -> None:
    cheaper = resident(home_id="home-5", money_cents=10_000)
    costlier = resident(home_id="home-3", money_cents=10_000)
    system = economy()
    system.migrate(cheaper, 0)
    system.migrate(costlier, 0)

    system.advance(cheaper, 7 * MINUTES_PER_DAY)
    system.advance(costlier, 7 * MINUTES_PER_DAY)

    assert cheaper.money_cents == 9_450
    assert costlier.money_cents == 9_150
    assert cheaper.total_recurring_expense_cents == 550
    assert costlier.total_recurring_expense_cents == 850


def test_due_period_is_exactly_once_and_catches_up_deterministically() -> None:
    agent = resident(money_cents=10_000)
    system = economy()
    system.migrate(agent, 360)
    due = 360 + 7 * MINUTES_PER_DAY

    assert system.advance(agent, due - 0.01) == []
    first = system.advance(agent, due)
    repeated = system.advance(agent, due + 100)
    caught_up = system.advance(agent, due + 2 * 7 * MINUTES_PER_DAY)

    assert [event.event_type for event in first] == [EventType.RECURRING_EXPENSE_PAID]
    assert repeated == []
    assert [event.event_type for event in caught_up] == [
        EventType.RECURRING_EXPENSE_PAID,
        EventType.RECURRING_EXPENSE_PAID,
    ]
    assert agent.last_recurring_expense_period == 3
    assert agent.money_cents == 8_050


def test_missed_expense_never_creates_debt_or_repeats() -> None:
    agent = resident(money_cents=100)
    system = economy()
    system.migrate(agent, 0)

    events = system.advance(agent, 7 * MINUTES_PER_DAY)
    repeated = system.advance(agent, 8 * MINUTES_PER_DAY)

    assert events[0].event_type == EventType.RECURRING_EXPENSE_MISSED
    assert agent.money_cents == 100
    assert agent.total_recurring_expense_cents == 0
    assert agent.missed_recurring_expense_count == 1
    assert agent.last_recurring_expense_period == 1
    assert repeated == []


def test_recurring_expense_preserves_one_food_package_for_survival() -> None:
    agent = resident(money_cents=4_000)
    system = economy()
    system.migrate(agent, 0)

    events = system.advance(agent, 7 * MINUTES_PER_DAY)

    assert events[0].event_type == EventType.RECURRING_EXPENSE_MISSED
    assert events[0].metadata["missed_reason"] == "SURVIVAL_RESERVE"
    assert events[0].metadata["protected_balance_cents"] == 3_600
    assert agent.money_cents == 4_000
    assert resource_service().can_buy_food(agent) is True


def test_low_reserve_event_is_a_rearmed_transition_not_tick_spam() -> None:
    agent = resident(money_cents=1_000)
    system = economy()
    system.migrate(agent, 0)
    agent.financial_reserve_low = False

    first = system.observe_reserve(agent)
    repeated = system.observe_reserve(agent)
    agent.money_cents = 10_000
    recovered = system.observe_reserve(agent)
    agent.money_cents = 500
    reentered = system.observe_reserve(agent)

    assert [event.event_type for event in first] == [EventType.FINANCIAL_RESERVE_LOW]
    assert repeated == []
    assert recovered == []
    assert [event.event_type for event in reentered] == [EventType.FINANCIAL_RESERVE_LOW]


def test_same_balance_but_lower_reserve_increases_explainable_work_pressure() -> None:
    low_agent, low_context = work_context(reserve_days=2)
    high_agent, high_context = work_context(reserve_days=30)
    engine = UtilityDecisionEngine()

    low_work = next(
        item
        for item in engine.evaluate(low_agent, low_context).actions
        if item.action == ActionType.WORK
    )
    high_work = next(
        item
        for item in engine.evaluate(high_agent, high_context).actions
        if item.action == ActionType.WORK
    )
    low_score = next(
        item.score for item in low_work.considerations if item.name == "financial_need"
    )
    high_score = next(
        item.score for item in high_work.considerations if item.name == "financial_need"
    )

    assert low_agent.money_cents == high_agent.money_cents
    assert low_score > high_score
    assert low_work.base_score is not None
    assert high_work.base_score is not None
    assert low_work.base_score > high_work.base_score


def test_critical_hunger_stays_authoritative_under_financial_pressure() -> None:
    agent, context = work_context(reserve_days=0, hunger=100)

    assert UtilityDecisionEngine().select(agent, context) == ActionType.EAT


def test_housing_comfort_only_moderately_changes_sleep_recovery() -> None:
    low = resident()
    high = resident()
    low.energy = high.energy = 0
    low.housing_comfort = 0
    high.housing_comfort = 100
    executor = ActionExecutor(resource_service(), EmploymentService(WorkPolicy(60, 120)))
    duration = ACTION_SPECS[ActionType.SLEEP].duration_minutes

    executor.begin(low, ActionType.SLEEP, 0)
    executor.begin(high, ActionType.SLEEP, 0)
    executor.advance(low, 0, duration)
    executor.advance(high, 0, duration)

    assert sleep_comfort_multiplier(50) == pytest.approx(1.0)
    assert low.energy == pytest.approx(86.4)
    assert high.energy == pytest.approx(93.6)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("money", "event_type"),
    [(10_000, EventType.RECURRING_EXPENSE_PAID), (0, EventType.RECURRING_EXPENSE_MISSED)],
)
async def test_restart_at_due_boundary_applies_paid_or_missed_period_once(
    tmp_path: Path, money: int, event_type: EventType
) -> None:
    database_path = tmp_path / f"restart-{money}.db"
    database_url = f"sqlite:///{database_path.as_posix()}"
    repository = WorldRepository(database_url)
    agents = create_agents(2026, create_locations())
    system = economy()
    for agent in agents:
        system.migrate(agent, 360)
    agents[0].money_cents = money
    due = 360 + 7 * MINUTES_PER_DAY
    repository.save(
        seed=2026,
        total_minutes=due - 1,
        event_sequence=0,
        agents=agents,
        new_events=[],
    )
    repository.close()
    settings = Settings(
        database_url=database_url,
        minutes_per_real_second=1,
        save_interval_seconds=999,
    )

    engine = SimulationEngine(settings, WorldRepository(database_url))
    crossed = await engine.step(1)
    first_balance = crossed.agents[0].money_cents
    assert (
        len(
            [
                event
                for event in crossed.events
                if event.type == event_type and event.agent_ids == [agents[0].id]
            ]
        )
        == 1
    )
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(database_url))
    after_restart = await resumed.step(1)
    assert after_restart.agents[0].money_cents == first_balance
    assert after_restart.agents[0].last_recurring_expense_period == 1
    assert (
        len(
            [
                event
                for event in after_restart.events
                if event.type == event_type and event.agent_ids == [agents[0].id]
            ]
        )
        == 1
    )
    await resumed.stop()
