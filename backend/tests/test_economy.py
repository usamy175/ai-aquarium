from pathlib import Path

import pytest

from ai_aquarium.actions import ACTION_SPECS, ActionExecutor
from ai_aquarium.clock import MINUTES_PER_DAY
from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import (
    ActionType,
    AgentState,
    EventType,
    HousingDecision,
    PersonalGoal,
    PersonalGoalType,
    WorldTime,
)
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


def mobility_economy() -> PersonalEconomySystem:
    return PersonalEconomySystem(
        resource_service(),
        EconomyParameters(
            period_days=7,
            basic_expense_cents=250,
            reserve_low_days=14,
            housing_evaluation_period_days=7,
            moving_cost_cents=1_200,
            move_cooldown_days=42,
            upgrade_stable_periods=3,
            downgrade_pressure_periods=2,
            upgrade_reserve_days=90,
            upgrade_projected_reserve_days=84,
            upgrade_coverage_ratio=1.05,
        ),
    )


def add_financial_period(
    agent: AgentState,
    *,
    income_cents: int,
    food_expense_cents: int,
    recurring_expense_cents: int,
    missed: bool = False,
) -> None:
    agent.total_income_cents += income_cents
    agent.total_food_expense_cents += food_expense_cents
    agent.total_recurring_expense_cents += recurring_expense_cents
    if missed:
        agent.missed_recurring_expense_count += 1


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


def test_stable_agent_can_make_a_sustainable_upgrade() -> None:
    agent = resident(home_id="home-1", money_cents=20_000)
    system = mobility_economy()
    system.migrate(agent, 0)

    events = []
    for period in range(1, 4):
        add_financial_period(
            agent,
            income_cents=8_000,
            food_expense_cents=5_000,
            recurring_expense_cents=650,
        )
        events = system.evaluate_housing(agent, period * 7 * MINUTES_PER_DAY)

    assert [event.event_type for event in events] == [EventType.HOME_CHANGED]
    assert agent.home_id == "home-4"
    assert agent.housing_comfort == 64
    assert agent.housing_cost_cents == 450
    assert agent.money_cents == 18_800
    assert agent.total_moving_expense_cents == 1_200
    assert agent.home_change_count == 1
    assert agent.last_home_change is not None
    assert agent.last_home_change.decision == HousingDecision.UPGRADE
    assert agent.last_home_change.stable_periods == 3
    assert agent.last_home_change.projected_coverage_ratio > 1.05


def test_high_instant_balance_without_income_does_not_enable_upgrade() -> None:
    agent = resident(home_id="home-1", money_cents=50_000)
    system = mobility_economy()
    system.migrate(agent, 0)

    for period in range(1, 4):
        add_financial_period(
            agent,
            income_cents=4_000,
            food_expense_cents=5_500,
            recurring_expense_cents=650,
        )
        assert system.evaluate_housing(
            agent, period * 7 * MINUTES_PER_DAY
        ) == []

    assert agent.home_id == "home-1"
    assert agent.home_change_count == 0
    assert agent.last_housing_evaluation is not None
    assert agent.last_housing_evaluation.decision == HousingDecision.STAY
    assert "INSUFFICIENT_STABILITY_HISTORY" in (
        agent.last_housing_evaluation.reason_codes
    )
    assert "PROJECTED_COST_NOT_SUSTAINABLE" in (
        agent.last_housing_evaluation.reason_codes
    )


def test_persistent_financial_pressure_enables_downgrade() -> None:
    agent = resident(home_id="home-3", money_cents=10_000)
    system = mobility_economy()
    system.migrate(agent, 0)

    add_financial_period(
        agent,
        income_cents=4_000,
        food_expense_cents=5_000,
        recurring_expense_cents=0,
        missed=True,
    )
    first = system.evaluate_housing(agent, 7 * MINUTES_PER_DAY)
    add_financial_period(
        agent,
        income_cents=4_000,
        food_expense_cents=5_000,
        recurring_expense_cents=0,
        missed=True,
    )
    second = system.evaluate_housing(agent, 14 * MINUTES_PER_DAY)

    assert first == []
    assert [event.event_type for event in second] == [EventType.HOME_CHANGED]
    assert second[0].metadata["direction"] == HousingDecision.DOWNGRADE.value
    assert agent.home_id == "home-2"
    assert agent.housing_cost_cents == 500
    assert agent.last_home_change is not None
    assert "PERSISTENT_FINANCIAL_PRESSURE" in agent.last_home_change.reason_codes
    assert agent.last_home_change.expected_expense_change_cents == -100


def test_critical_survival_need_prioritizes_survival_over_move() -> None:
    agent = resident(home_id="home-1", money_cents=20_000)
    system = mobility_economy()
    system.migrate(agent, 0)
    agent.housing_stable_periods = 2
    agent.hunger = 95
    add_financial_period(
        agent,
        income_cents=8_000,
        food_expense_cents=5_000,
        recurring_expense_cents=650,
    )

    assert system.evaluate_housing(agent, 7 * MINUTES_PER_DAY) == []
    assert agent.home_id == "home-1"
    assert agent.last_housing_evaluation is not None
    assert agent.last_housing_evaluation.reason_codes == [
        "CRITICAL_SURVIVAL_NEED"
    ]


def test_long_cooldown_prevents_repeated_moves() -> None:
    agent = resident(home_id="home-1", money_cents=30_000)
    system = mobility_economy()
    system.migrate(agent, 0)
    agent.housing_stable_periods = 2
    add_financial_period(
        agent,
        income_cents=8_000,
        food_expense_cents=5_000,
        recurring_expense_cents=650,
    )
    first = system.evaluate_housing(agent, 7 * MINUTES_PER_DAY)
    agent.housing_stable_periods = 10
    add_financial_period(
        agent,
        income_cents=8_000,
        food_expense_cents=5_000,
        recurring_expense_cents=700,
    )
    repeated = system.evaluate_housing(agent, 14 * MINUTES_PER_DAY)

    assert len(first) == 1
    assert repeated == []
    assert agent.home_id == "home-4"
    assert agent.home_change_count == 1
    assert agent.last_housing_evaluation is not None
    assert agent.last_housing_evaluation.reason_codes == [
        "MOVE_COOLDOWN_ACTIVE"
    ]


def test_active_savings_goal_delays_upgrade_but_not_needed_downgrade() -> None:
    saver = resident(home_id="home-1", money_cents=30_000)
    pressured = resident(home_id="home-3", money_cents=10_000)
    system = mobility_economy()
    for agent in (saver, pressured):
        system.migrate(agent, 0)
        agent.personal_goal = PersonalGoal(
            id=f"goal-{agent.id}",
            type=PersonalGoalType.BUILD_SAVINGS,
            started_at=0,
            updated_at=0,
            minimum_duration_until=4 * MINUTES_PER_DAY,
            deadline_at=24 * MINUTES_PER_DAY,
            last_progress_at=0,
            target=50_000,
        )

    saver.housing_stable_periods = 2
    add_financial_period(
        saver,
        income_cents=8_000,
        food_expense_cents=5_000,
        recurring_expense_cents=650,
    )
    assert system.evaluate_housing(saver, 7 * MINUTES_PER_DAY) == []
    assert saver.last_housing_evaluation is not None
    assert "ACTIVE_SAVINGS_GOAL_CAUTION" in (
        saver.last_housing_evaluation.reason_codes
    )
    assert saver.home_id == "home-1"

    pressured.housing_pressure_periods = 1
    add_financial_period(
        pressured,
        income_cents=4_000,
        food_expense_cents=5_000,
        recurring_expense_cents=0,
        missed=True,
    )
    events = system.evaluate_housing(pressured, 7 * MINUTES_PER_DAY)
    assert len(events) == 1
    assert pressured.home_id == "home-2"
    assert pressured.last_home_change is not None
    assert pressured.last_home_change.decision == HousingDecision.DOWNGRADE


def test_restart_before_and_after_move_is_idempotent_and_new_charge_is_used(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'housing-restart.db').as_posix()}"
    agent = resident(home_id="home-1", money_cents=30_000)
    system = mobility_economy()
    system.migrate(agent, 0)
    agent.housing_stable_periods = 2
    add_financial_period(
        agent,
        income_cents=8_000,
        food_expense_cents=5_000,
        recurring_expense_cents=650,
    )
    repository = WorldRepository(database_url)
    repository.save(
        seed=2026,
        total_minutes=7 * MINUTES_PER_DAY,
        event_sequence=0,
        agents=[agent],
        new_events=[],
    )
    before = repository.load()
    assert before is not None

    events = system.evaluate_housing(
        before.agents[0], 7 * MINUTES_PER_DAY
    )
    assert len(events) == 1
    repository.save(
        seed=2026,
        total_minutes=7 * MINUTES_PER_DAY,
        event_sequence=0,
        agents=before.agents,
        new_events=[],
    )
    after = repository.load()
    assert after is not None
    moved = after.agents[0]
    balance_after_move = moved.money_cents
    assert moved.home_id == "home-4"
    assert moved.last_home_change is not None
    assert system.evaluate_housing(moved, 7 * MINUTES_PER_DAY) == []
    assert moved.money_cents == balance_after_move
    moved.last_recurring_expense_period = 1
    recurring = system.advance(moved, 14 * MINUTES_PER_DAY)

    assert recurring[0].event_type == EventType.RECURRING_EXPENSE_PAID
    assert recurring[0].metadata["housing_cost_cents"] == 450
    assert recurring[0].metadata["total_cost_cents"] == 700
    assert moved.money_cents == balance_after_move - 700
    repository.close()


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
