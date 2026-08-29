from pathlib import Path

import pytest

from ai_aquarium.actions import ActionExecutor
from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import ActionStatus, ActionType, AgentState, EventType, WorldTime
from ai_aquarium.employment import EmploymentService, WorkPolicy
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.resources import AgentResourceService, FoodMarketPolicy
from ai_aquarium.simulation import SimulationEngine


def policy() -> FoodMarketPolicy:
    return FoodMarketPolicy(
        unit_price_cents=1_200,
        purchase_units=3,
        hunger_recovery_per_unit=70,
        low_money_threshold_cents=2_000,
        low_food_threshold_units=0,
    )


def executor() -> ActionExecutor:
    return ActionExecutor(
        AgentResourceService(policy()),
        EmploymentService(WorkPolicy(60, 120)),
    )


def agent(*, money_cents: int = 7_200, food_units: int = 0) -> AgentState:
    return AgentState(
        id="agent-resource",
        name="Recurso",
        age=30,
        x=100,
        y=100,
        target_x=100,
        target_y=100,
        speed=25,
        color="#ffffff",
        activity="Passeando",
        home_id="home-1",
        hunger=90,
        energy=90,
        money_cents=money_cents,
        food_units=food_units,
    )


def noon() -> WorldTime:
    return WorldTime(day=1, hour=12, minute=0, total_minutes=720)


def settings_for(path: Path, **overrides: int) -> Settings:
    return Settings(
        database_url=f"sqlite:///{path.as_posix()}",
        save_interval_seconds=999,
        **overrides,
    )


def test_initial_balance_and_food_are_configurable(tmp_path: Path) -> None:
    settings = settings_for(
        tmp_path / "initial.db",
        initial_agent_money_cents=9_999,
        initial_agent_food_units=2,
    )
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))

    assert {resident.money_cents for resident in engine.agents} == {9_999}
    assert {resident.food_units for resident in engine.agents} == {2}


def test_valid_purchase_uses_integer_cents_and_never_goes_negative() -> None:
    resident = agent(money_cents=3_600)
    resources = AgentResourceService(policy())

    transaction = resources.buy_food(resident)
    rejected = resources.buy_food(resident)

    assert transaction.applied is True
    assert resident.money_cents == 0
    assert resident.food_units == 3
    assert resident.total_food_expense_cents == 3_600
    assert rejected.applied is False
    assert resident.money_cents == 0
    assert resident.food_units == 3
    assert resident.total_food_expense_cents == 3_600


def test_food_consumption_uses_one_real_unit_and_cannot_create_food() -> None:
    resident = agent(food_units=1)
    resources = AgentResourceService(policy())

    consumed = resources.consume_food(resident)
    rejected = resources.consume_food(resident)

    assert consumed.applied is True
    assert consumed.food_became_low is True
    assert rejected.applied is False
    assert resident.food_units == 0


@pytest.mark.parametrize(
    ("food_units", "money_cents", "expected"),
    [
        (1, 0, ActionType.EAT),
        (0, 3_600, ActionType.BUY_FOOD),
        (0, 3_599, ActionType.WANDER),
    ],
)
def test_selection_distinguishes_food_and_affordability(
    food_units: int, money_cents: int, expected: ActionType
) -> None:
    resident = agent(food_units=food_units, money_cents=money_cents)
    resources = AgentResourceService(policy())
    context = DecisionContext(
        world_time=noon(),
        food_available=resources.can_eat(resident),
        can_afford_food=resources.can_buy_food(resident),
        work_available=False,
        work_urgency=0,
        food_package_price_cents=policy().package_price_cents,
    )

    assert UtilityDecisionEngine().select(resident, context) == expected


def test_buy_effect_and_events_are_applied_only_once() -> None:
    resident = agent(money_cents=3_600)
    action_executor = executor()
    started = action_executor.begin(resident, ActionType.BUY_FOOD, 100)

    first = action_executor.advance(resident, 100, 110)
    repeated = action_executor.advance(resident, 100, 120)

    assert [event.event_type for event in started] == [
        EventType.FOOD_PURCHASE_STARTED
    ]
    assert EventType.FOOD_PURCHASED in {event.event_type for event in first.events}
    assert repeated.events == []
    assert resident.money_cents == 0
    assert resident.food_units == 3


def test_buy_action_rejects_insufficient_money_with_structured_event() -> None:
    resident = agent(money_cents=3_599)
    action_executor = executor()

    events = action_executor.begin(resident, ActionType.BUY_FOOD, 100)

    assert resident.current_action == ActionType.WANDER
    assert resident.money_cents == 3_599
    assert resident.food_units == 0
    assert [event.event_type for event in events] == [
        EventType.FOOD_PURCHASE_FAILED
    ]
    assert events[0].metadata["total_price_cents"] == 3_600


def test_eat_is_unavailable_without_food() -> None:
    resident = agent(food_units=0)
    action_executor = executor()

    events = action_executor.begin(resident, ActionType.EAT, 100)

    assert events == []
    assert resident.current_action == ActionType.WANDER


def test_legacy_in_progress_meal_without_food_is_safely_reset() -> None:
    resident = agent(food_units=0)
    resident.current_action = ActionType.EAT
    resident.action_status = ActionStatus.IN_PROGRESS
    resident.action_started_at = 90
    resident.action_execution_started_at = 90
    resident.action_duration_minutes = 20
    resident.action_progress = 0.5
    action_executor = executor()

    was_reset = action_executor.normalize_persisted_state(resident, 100)

    assert was_reset is True
    assert resident.current_action == ActionType.WANDER
    assert resident.action_progress == 0


@pytest.mark.asyncio
async def test_agent_travels_to_market_then_buys_and_emits_metadata(
    tmp_path: Path,
) -> None:
    settings = settings_for(tmp_path / "market.db")
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    resident = engine.agents[0]
    resident.hunger = 90
    resident.energy = 90
    resident.food_units = 0
    resident.money_cents = 7_200

    selected = await engine.step(0.2)
    arrived = await engine.step(30)
    purchased = await engine.step(2)
    market = next(location for location in engine.locations if location.id == "market")

    assert selected.agents[0].current_action == ActionType.BUY_FOOD
    assert selected.agents[0].action_status == ActionStatus.MOVING_TO_TARGET
    assert arrived.agents[0].action_status == ActionStatus.IN_PROGRESS
    assert market.x <= arrived.agents[0].x <= market.x + market.width
    assert market.y <= arrived.agents[0].y <= market.y + market.height
    assert purchased.agents[0].money_cents == 3_600
    assert purchased.agents[0].food_units == 3
    purchase_event = next(
        event
        for event in purchased.events
        if event.type == EventType.FOOD_PURCHASED
        and event.agent_ids == [resident.id]
    )
    assert purchase_event.location_id == "market"
    assert purchase_event.metadata["money_before_cents"] == 7_200
    assert purchase_event.metadata["money_after_cents"] == 3_600
    assert purchase_event.metadata["quantity"] == 3


@pytest.mark.asyncio
async def test_restart_during_market_travel_and_purchase_is_idempotent(
    tmp_path: Path,
) -> None:
    settings = settings_for(tmp_path / "restart.db")
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    resident = engine.agents[0]
    resident.hunger = 90
    resident.energy = 90
    resident.food_units = 0
    resident.money_cents = 7_200
    await engine.step(0.2)
    await engine.stop()

    traveling = SimulationEngine(settings, WorldRepository(settings.database_url))
    assert traveling.agents[0].current_action == ActionType.BUY_FOOD
    assert traveling.agents[0].action_status == ActionStatus.MOVING_TO_TARGET
    assert traveling.agents[0].money_cents == 7_200
    await traveling.step(30)
    await traveling.step(1)
    await traveling.stop()

    purchasing = SimulationEngine(settings, WorldRepository(settings.database_url))
    assert purchasing.agents[0].current_action == ActionType.BUY_FOOD
    assert purchasing.agents[0].action_status == ActionStatus.IN_PROGRESS
    assert purchasing.agents[0].money_cents == 7_200
    await purchasing.step(1)
    await purchasing.stop()

    completed = SimulationEngine(settings, WorldRepository(settings.database_url))
    assert completed.agents[0].money_cents == 3_600
    assert completed.agents[0].food_units == 3
    purchase_events = [
        event
        for event in completed.events
        if event.type == EventType.FOOD_PURCHASED
        and event.agent_ids == [resident.id]
    ]
    assert len(purchase_events) == 1


@pytest.mark.asyncio
async def test_resources_persist_after_food_is_consumed(tmp_path: Path) -> None:
    settings = settings_for(tmp_path / "consume-restart.db", initial_agent_food_units=1)
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    resident = engine.agents[0]
    resident.hunger = 90
    resident.energy = 90
    await engine.step(0.2)
    await engine.step(4)
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(settings.database_url))

    assert resumed.agents[0].food_units == 0
    assert resumed.agents[0].money_cents == 7_200
