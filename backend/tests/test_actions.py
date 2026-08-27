from pathlib import Path

import pytest

from ai_aquarium.actions import ACTION_SPECS, ActionConflictError, ActionExecutor
from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import (
    ActionStatus,
    ActionType,
    AgentState,
    EventType,
    WorldTime,
)
from ai_aquarium.employment import EmploymentService, WorkPolicy
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.resources import AgentResourceService, FoodMarketPolicy
from ai_aquarium.simulation import SimulationEngine


def make_agent(
    *, hunger: float = 20, energy: float = 80, money_cents: int = 7_200,
    food_units: int = 1,
) -> AgentState:
    return AgentState(
        id="agent-action",
        name="Ação",
        age=30,
        x=100,
        y=100,
        target_x=200,
        target_y=200,
        speed=25,
        color="#ffffff",
        activity="Passeando",
        home_id="home-1",
        hunger=hunger,
        energy=energy,
        money_cents=money_cents,
        food_units=food_units,
    )


def make_executor() -> ActionExecutor:
    return ActionExecutor(
        AgentResourceService(
            FoodMarketPolicy(
                unit_price_cents=1_200,
                purchase_units=3,
                hunger_recovery_per_unit=70,
                low_money_threshold_cents=2_000,
                low_food_threshold_units=0,
            )
        ),
        EmploymentService(WorkPolicy(60, 120)),
    )


def world_time(hour: int = 12) -> WorldTime:
    total_minutes = 24 * 60 + hour * 60
    return WorldTime(
        day=2,
        hour=hour,
        minute=0,
        total_minutes=total_minutes,
    )


def test_eating_takes_time_reduces_hunger_and_emits_events() -> None:
    agent = make_agent(hunger=90)
    executor = make_executor()

    started = executor.begin(agent, ActionType.EAT, 100)
    halfway = executor.advance(agent, 100, 110)
    finished = executor.advance(agent, 110, 120)

    assert [event.event_type for event in started] == [EventType.EATING_STARTED]
    assert halfway.completed is False
    assert agent.action_progress == 1
    assert agent.hunger == pytest.approx(20)
    assert finished.completed is True
    assert agent.food_units == 0
    assert [event.event_type for event in finished.events] == [
        EventType.FOOD_CONSUMED,
        EventType.FOOD_LOW,
        EventType.AGENT_ATE,
        EventType.EATING_FINISHED,
    ]


def test_rest_and_sleep_recover_different_amounts_within_bounds() -> None:
    rest_agent = make_agent(energy=30)
    sleep_agent = make_agent(energy=10)
    executor = make_executor()

    executor.begin(rest_agent, ActionType.REST, 0)
    rest_update = executor.advance(
        rest_agent, 0, ACTION_SPECS[ActionType.REST].duration_minutes
    )
    executor.begin(sleep_agent, ActionType.SLEEP, 0)
    sleep_update = executor.advance(
        sleep_agent, 0, ACTION_SPECS[ActionType.SLEEP].duration_minutes
    )

    assert rest_update.completed is True
    assert rest_agent.energy == pytest.approx(55)
    assert sleep_update.completed is True
    assert sleep_agent.energy == 100
    assert sleep_agent.energy > rest_agent.energy


def test_action_duration_and_progress_are_based_on_simulated_minutes() -> None:
    agent = make_agent(energy=30)
    executor = make_executor()
    executor.begin(agent, ActionType.REST, 500)

    almost_done = executor.advance(agent, 500, 559)

    assert almost_done.completed is False
    assert agent.action_progress == pytest.approx(59 / 60)
    assert executor.advance(agent, 559, 560).completed is True


def test_incompatible_actions_cannot_overlap() -> None:
    agent = make_agent(hunger=90, energy=10)
    executor = make_executor()
    executor.begin(agent, ActionType.EAT, 100)

    with pytest.raises(ActionConflictError):
        executor.begin(agent, ActionType.SLEEP, 101)

    assert agent.current_action == ActionType.EAT
    assert agent.action_status == ActionStatus.IN_PROGRESS


@pytest.mark.parametrize(
    ("hunger", "energy", "hour", "expected"),
    [
        (90, 10, 12, ActionType.SLEEP),
        (90, 80, 12, ActionType.EAT),
        (20, 40, 12, ActionType.REST),
        (20, 60, 23, ActionType.SLEEP),
        (20, 80, 12, ActionType.WANDER),
    ],
)
def test_utility_selection_responds_to_need_pressure(
    hunger: float, energy: float, hour: int, expected: ActionType
) -> None:
    agent = make_agent(hunger=hunger, energy=energy)
    context = DecisionContext(
        world_time=world_time(hour),
        food_available=True,
        can_afford_food=True,
        work_available=False,
        work_urgency=0,
        food_package_price_cents=3_600,
    )

    assert UtilityDecisionEngine().select(agent, context) == expected


@pytest.mark.asyncio
async def test_engine_eats_emits_events_and_returns_to_wandering(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'eat.db').as_posix()}"
    settings = Settings(database_url=database_url, save_interval_seconds=999)
    engine = SimulationEngine(settings, WorldRepository(database_url))
    agent = engine.agents[0]
    agent.hunger = 80
    agent.energy = 90
    agent.food_units = 1

    started = await engine.step(0.2)
    finished = await engine.step(4)
    agent_events = [event.type for event in finished.events if agent.id in event.agent_ids]

    assert started.agents[0].current_action == ActionType.EAT
    assert finished.agents[0].current_action == ActionType.WANDER
    assert finished.agents[0].hunger < 20
    assert EventType.EATING_STARTED in agent_events
    assert EventType.AGENT_ATE in agent_events
    assert EventType.EATING_FINISHED in agent_events


@pytest.mark.asyncio
async def test_action_state_survives_repository_and_engine_restart(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'restart.db').as_posix()}"
    repository = WorldRepository(database_url)
    settings = Settings(database_url=database_url, save_interval_seconds=999)
    engine = SimulationEngine(settings, repository)
    agent = engine.agents[0]
    agent.hunger = 90
    agent.food_units = 1
    await engine.step(0.2)
    await engine.step(2)
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(database_url))
    resumed_agent = resumed.agents[0]

    assert resumed_agent.current_action == ActionType.EAT
    assert resumed_agent.action_status == ActionStatus.IN_PROGRESS
    assert 0 < resumed_agent.action_progress < 1
    await resumed.step(2)
    assert resumed.agents[0].current_action == ActionType.WANDER


@pytest.mark.asyncio
async def test_sleep_remains_consistent_across_restart(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'sleep-restart.db').as_posix()}"
    settings = Settings(database_url=database_url, save_interval_seconds=999)
    engine = SimulationEngine(settings, WorldRepository(database_url))
    agent = engine.agents[0]
    agent.energy = 10
    agent.hunger = 20

    await engine.step(0.2)
    await engine.step(20)
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(database_url))
    resumed_agent = resumed.agents[0]
    progress_before = resumed_agent.action_progress

    assert resumed_agent.current_action == ActionType.SLEEP
    assert resumed_agent.action_status == ActionStatus.IN_PROGRESS
    assert 0 < progress_before < 1
    await resumed.step(64)
    assert resumed.agents[0].current_action == ActionType.WANDER
    assert resumed.agents[0].energy > 70


@pytest.mark.asyncio
async def test_rule_actions_are_deterministic_for_the_same_seed(tmp_path: Path) -> None:
    first_url = f"sqlite:///{(tmp_path / 'first.db').as_posix()}"
    second_url = f"sqlite:///{(tmp_path / 'second.db').as_posix()}"
    first_settings = Settings(
        database_url=first_url, seed=919, save_interval_seconds=999
    )
    second_settings = Settings(
        database_url=second_url, seed=919, save_interval_seconds=999
    )
    first = SimulationEngine(first_settings, WorldRepository(first_url))
    second = SimulationEngine(second_settings, WorldRepository(second_url))

    for _ in range(300):
        first_snapshot = await first.step(1)
        second_snapshot = await second.step(1)

    assert first_snapshot.agents == second_snapshot.agents
    assert first_snapshot.events == second_snapshot.events
