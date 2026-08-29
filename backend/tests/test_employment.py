from pathlib import Path

import pytest

from ai_aquarium.actions import ActionConflictError, ActionExecutor
from ai_aquarium.clock import WorldClock
from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import (
    ActionStatus,
    ActionType,
    AgentState,
    EventType,
    SocialInteractionPhase,
    WorldTime,
)
from ai_aquarium.employment import (
    EMPLOYMENT_VERSION,
    JOB_DEFINITIONS,
    EmploymentService,
    JobDefinition,
    WorkPolicy,
    apply_employment,
    generate_employment,
)
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.resources import AgentResourceService, FoodMarketPolicy
from ai_aquarium.simulation import SimulationEngine


def make_settings(path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{path.as_posix()}",
        save_interval_seconds=999,
        recent_event_limit=500,
    )


def make_agent(
    *,
    hunger: float = 20,
    energy: float = 90,
    money_cents: int = 7_200,
    food_units: int = 0,
) -> AgentState:
    return AgentState(
        id="agent-work",
        name="Trabalhador",
        age=30,
        x=100,
        y=100,
        target_x=100,
        target_y=100,
        speed=25,
        color="#fff",
        activity="Passeando",
        home_id="home-1",
        hunger=hunger,
        energy=energy,
        money_cents=money_cents,
        food_units=food_units,
        profession="Artesão",
        workplace_id="workplace",
        work_start_minute=8 * 60,
        work_end_minute=16 * 60,
        salary_cents=1_200,
    )


def make_executor() -> ActionExecutor:
    resources = AgentResourceService(
        FoodMarketPolicy(
            unit_price_cents=1_200,
            purchase_units=3,
            hunger_recovery_per_unit=70,
            low_money_threshold_cents=2_000,
            low_food_threshold_units=0,
        )
    )
    return ActionExecutor(resources, EmploymentService(WorkPolicy(60, 120)))


def at_time(day: int, hour: int, minute: int = 0) -> WorldTime:
    total = (day - 1) * 24 * 60 + hour * 60 + minute
    return WorldTime(
        day=day,
        hour=hour,
        minute=minute,
        total_minutes=total,
    )


def at_minute(day: int, minute_of_day: int) -> WorldTime:
    return at_time(day, minute_of_day // 60, minute_of_day % 60)


@pytest.mark.parametrize(
    (
        "hunger",
        "energy",
        "food_units",
        "money_cents",
        "work_available",
        "expected",
    ),
    [
        (20, 90, 0, 0, True, ActionType.WORK),
        (90, 90, 1, 0, True, ActionType.EAT),
        (90, 90, 0, 3_600, True, ActionType.BUY_FOOD),
        (90, 90, 0, 0, True, ActionType.WORK),
        (20, 10, 0, 0, True, ActionType.SLEEP),
        (20, 40, 0, 0, True, ActionType.REST),
        (20, 40, 0, 0, False, ActionType.REST),
    ],
)
def test_work_selection_respects_need_priority_and_avoids_money_deadlock(
    hunger: float,
    energy: float,
    food_units: int,
    money_cents: int,
    work_available: bool,
    expected: ActionType,
) -> None:
    resident = make_agent(
        hunger=hunger,
        energy=energy,
        food_units=food_units,
        money_cents=money_cents,
    )
    context = DecisionContext(
        world_time=at_time(1, 7),
        food_available=food_units > 0,
        can_afford_food=money_cents >= 3_600,
        work_available=work_available,
        work_urgency=0.65 if work_available else 0,
        food_package_price_cents=3_600,
    )

    assert UtilityDecisionEngine().select(resident, context) == expected


def test_work_schedule_resets_on_the_next_day() -> None:
    resident = make_agent()
    employment = EmploymentService(WorkPolicy(60, 120))

    assert employment.available_work_day(resident, at_time(1, 7)) == 1
    resident.current_work_day = 1
    assert employment.pay_salary(resident).applied is True
    resident.current_work_day = None

    assert employment.available_work_day(resident, at_time(1, 9)) is None
    assert employment.available_work_day(resident, at_time(2, 7)) == 2
    assert employment.available_work_day(resident, at_time(2, 11)) is None


@pytest.mark.parametrize("job", JOB_DEFINITIONS, ids=lambda job: job.id)
def test_each_job_uses_its_own_schedule_and_salary(job: JobDefinition) -> None:
    resident = make_agent(money_cents=0)
    apply_employment(resident, job)
    employment = EmploymentService(WorkPolicy(60, 120))

    assert employment.available_work_day(
        resident, at_minute(1, resident.work_start_minute - 60)
    ) == 1
    assert employment.available_work_day(
        resident, at_minute(1, resident.work_start_minute + 60)
    ) == 1
    assert employment.available_work_day(
        resident, at_minute(1, resident.work_end_minute)
    ) is None
    resident.current_work_day = 1
    payment = employment.pay_salary(resident)
    assert payment.applied is True
    assert payment.salary_cents == resident.salary_cents
    assert resident.money_cents == resident.salary_cents


def test_salary_payment_is_idempotent_for_the_same_work_day() -> None:
    resident = make_agent(money_cents=0)
    resident.current_work_day = 3
    employment = EmploymentService(WorkPolicy(60, 120))

    first = employment.pay_salary(resident)
    repeated = employment.pay_salary(resident)

    assert first.applied is True
    assert repeated.applied is False
    assert resident.money_cents == 1_200
    assert resident.total_income_cents == 1_200
    assert resident.last_paid_work_day == 3


def test_work_cannot_overlap_another_timed_action() -> None:
    resident = make_agent()
    resident.current_work_day = 1
    executor = make_executor()
    executor.begin(resident, ActionType.WORK, 480)

    with pytest.raises(ActionConflictError):
        executor.begin(resident, ActionType.SLEEP, 481)

    assert resident.current_action == ActionType.WORK


@pytest.mark.asyncio
async def test_worker_travels_to_work_completes_shift_and_receives_salary(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path / "work.db")
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    resident = engine.agents[0]
    resident.hunger = 90
    resident.energy = 90
    resident.money_cents = 0
    resident.food_units = 0
    initial_money = resident.money_cents
    queue = engine.subscribe()

    selected = await engine.step(12)
    selected_envelope = await queue.get()
    arrived = await engine.step(30)
    midway = await engine.step(39)
    finished = await engine.step(39)
    worker = finished.agents[0]
    workplace = next(
        location for location in engine.locations if location.id == resident.workplace_id
    )

    assert selected.agents[0].current_action == ActionType.WORK
    assert selected.agents[0].action_status == ActionStatus.MOVING_TO_TARGET
    assert selected.agents[0].destination_id == resident.workplace_id
    assert selected_envelope.data.agents[0].current_action == ActionType.WORK
    assert selected_envelope.data.agents[0].profession == resident.profession
    assert arrived.agents[0].action_status == ActionStatus.IN_PROGRESS
    assert workplace.x <= arrived.agents[0].x <= workplace.x + workplace.width
    assert workplace.y <= arrived.agents[0].y <= workplace.y + workplace.height
    assert midway.agents[0].money_cents == initial_money
    assert worker.current_action == ActionType.WANDER
    assert worker.money_cents == initial_money + resident.salary_cents
    assert worker.last_paid_work_day == 1
    event_types = {
        event.type
        for event in finished.events
        if event.agent_ids == [resident.id]
    }
    assert {
        EventType.WORK_COMMUTE_STARTED,
        EventType.WORK_STARTED,
        EventType.WORK_FINISHED,
        EventType.SALARY_RECEIVED,
    }.issubset(event_types)
    salary_event = next(
        event
        for event in finished.events
        if event.type == EventType.SALARY_RECEIVED
        and event.agent_ids == [resident.id]
    )
    assert salary_event.metadata["work_day"] == 1
    assert salary_event.metadata["money_before_cents"] == initial_money
    assert salary_event.metadata["money_after_cents"] == (
        initial_money + resident.salary_cents
    )
    assert salary_event.metadata["workplace_id"] == resident.workplace_id
    assert salary_event.metadata["duration_minutes"] == 390
    await engine.stop()


@pytest.mark.asyncio
async def test_early_worker_waits_until_shift_start(tmp_path: Path) -> None:
    settings = make_settings(tmp_path / "early.db")
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    resident = engine.agents[0]
    workplace = next(
        location for location in engine.locations if location.id == resident.workplace_id
    )
    resident.x = workplace.x + 30
    resident.y = workplace.y + 30
    resident.target_x = resident.x
    resident.target_y = resident.y
    resident.hunger = 20
    resident.energy = 90

    waiting = await engine.step(12)
    started = await engine.step(12)

    assert waiting.agents[0].current_action == ActionType.WORK
    assert waiting.agents[0].action_status == ActionStatus.WAITING_TO_START
    assert waiting.agents[0].action_progress == 0
    assert started.agents[0].action_status == ActionStatus.IN_PROGRESS
    assert started.agents[0].action_execution_started_at == resident.work_start_minute
    work_starts = [
        event
        for event in started.events
        if event.type == EventType.WORK_STARTED
        and event.agent_ids == [resident.id]
    ]
    assert len(work_starts) == 1
    await engine.stop()


@pytest.mark.asyncio
async def test_market_distinguishes_worker_and_food_customer(tmp_path: Path) -> None:
    settings = make_settings(tmp_path / "market-roles.db")
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    worker = next(agent for agent in engine.agents if agent.workplace_id == "market")
    customer = next(agent for agent in engine.agents if agent.workplace_id != "market")
    worker.hunger = 90
    worker.energy = 90
    worker.money_cents = 0
    worker.food_units = 0
    customer.hunger = 90
    customer.energy = 90
    customer.money_cents = 7_200
    customer.food_units = 0

    snapshot = await engine.step(12)
    worker_view = next(agent for agent in snapshot.agents if agent.id == worker.id)
    customer_view = next(agent for agent in snapshot.agents if agent.id == customer.id)

    assert worker_view.current_action == ActionType.WORK
    assert customer_view.current_action == ActionType.BUY_FOOD
    assert worker_view.destination_id == "market"
    assert customer_view.destination_id == "market"
    assert worker_view.current_work_day == 1
    assert customer_view.current_work_day is None
    await engine.stop()


@pytest.mark.asyncio
async def test_coworkers_can_start_and_resume_socializing_at_their_workplace(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path / "workplace-social.db")
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    engine.clock = WorldClock(20 * 60)
    coworkers = [agent for agent in engine.agents if agent.workplace_id == "market"][:2]
    market = next(location for location in engine.locations if location.id == "market")
    for index, agent in enumerate(coworkers):
        agent.x = market.x + 45 + index * 4
        agent.y = market.y + 55
        agent.target_x = agent.x
        agent.target_y = agent.y
        agent.hunger = 10
        agent.energy = 95
        agent.personality = agent.personality.model_copy(update={"sociability": 100})
    for agent in engine.agents:
        if agent not in coworkers:
            agent.social_cooldown_until = 10_000

    snapshot = await engine.step(0.2)
    socializing = [
        agent for agent in snapshot.agents if agent.id in {item.id for item in coworkers}
    ]
    assert all(agent.current_action == ActionType.SOCIALIZE for agent in socializing)
    assert len(snapshot.active_social_interactions) == 1
    interaction = snapshot.active_social_interactions[0]
    assert interaction.location_id == "market"
    assert interaction.phase == SocialInteractionPhase.APPROACHING
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(settings.database_url))
    restored = resumed.snapshot()
    assert len(restored.active_social_interactions) == 1
    assert restored.active_social_interactions[0].location_id == "market"
    assert all(
        agent.current_action == ActionType.SOCIALIZE
        for agent in restored.agents
        if agent.id in {item.id for item in coworkers}
    )
    await resumed.stop()


@pytest.mark.asyncio
async def test_restart_during_commute_preserves_work_destination(tmp_path: Path) -> None:
    settings = make_settings(tmp_path / "commute-restart.db")
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    resident = engine.agents[0]
    resident.hunger = 20
    resident.energy = 90
    await engine.step(12)
    await engine.step(2)
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(settings.database_url))
    worker = resumed.agents[0]

    assert worker.current_action == ActionType.WORK
    assert worker.action_status == ActionStatus.MOVING_TO_TARGET
    assert worker.destination_id == worker.workplace_id
    assert worker.current_work_day == 1
    assert worker.last_paid_work_day == 0
    await resumed.stop()


@pytest.mark.asyncio
async def test_restart_mid_shift_pays_exactly_once_and_does_not_repay(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path / "shift-restart.db")
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    resident = engine.agents[0]
    workplace = next(
        location for location in engine.locations if location.id == resident.workplace_id
    )
    resident.x = workplace.x + 30
    resident.y = workplace.y + 30
    resident.target_x = resident.x
    resident.target_y = resident.y
    resident.hunger = 20
    resident.energy = 90
    initial_money = resident.money_cents
    await engine.step(12)
    await engine.step(12)
    await engine.step(24)
    await engine.stop()

    working = SimulationEngine(settings, WorldRepository(settings.database_url))
    assert working.agents[0].current_action == ActionType.WORK
    assert working.agents[0].action_status == ActionStatus.IN_PROGRESS
    assert working.agents[0].action_progress == pytest.approx(0.25)
    assert working.agents[0].money_cents == initial_money
    await working.step(72)
    await working.stop()

    paid = SimulationEngine(settings, WorldRepository(settings.database_url))
    worker = paid.agents[0]
    assert worker.current_action == ActionType.WANDER
    assert worker.money_cents == initial_money + worker.salary_cents
    assert worker.last_paid_work_day == 1
    salary_events = [
        event
        for event in paid.events
        if event.type == EventType.SALARY_RECEIVED
        and event.agent_ids == [worker.id]
    ]
    assert len(salary_events) == 1
    await paid.step(1)
    assert paid.agents[0].money_cents == initial_money + worker.salary_cents
    await paid.stop()


@pytest.mark.asyncio
async def test_legacy_job_migration_waits_for_active_shift_completion(
    tmp_path: Path,
) -> None:
    settings = make_settings(tmp_path / "legacy-shift.db")
    engine = SimulationEngine(settings, WorldRepository(settings.database_url))
    resident = engine.agents[0]
    resident.profession = "Profissão legada"
    resident.workplace_id = "workplace"
    resident.work_start_minute = 6 * 60
    resident.work_end_minute = 16 * 60
    resident.salary_cents = 1_200
    resident.employment_version = 1
    resident.current_action = ActionType.WORK
    resident.action_status = ActionStatus.IN_PROGRESS
    resident.action_started_at = 6 * 60
    resident.action_execution_started_at = 6 * 60
    resident.action_duration_minutes = 10 * 60
    resident.current_work_day = 1
    resident.money_cents = 0
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(settings.database_url))
    legacy_worker = resumed.agents[0]
    assert legacy_worker.current_action == ActionType.WORK
    assert legacy_worker.profession == "Profissão legada"
    assert legacy_worker.employment_version == 1

    completed = await resumed.step(120)
    migrated = completed.agents[0]
    expected = generate_employment(
        resumed.seed, [agent.id for agent in resumed.agents]
    )[migrated.id]
    assert migrated.current_action != ActionType.WORK
    assert migrated.money_cents == 1_200
    assert migrated.last_paid_work_day == 1
    assert migrated.employment_version == EMPLOYMENT_VERSION
    assert (migrated.profession, migrated.workplace_id, migrated.salary_cents) == (
        expected.profession,
        expected.workplace_id,
        expected.salary_cents,
    )
    salary_events = [
        event
        for event in completed.events
        if event.type == EventType.SALARY_RECEIVED
        and event.agent_ids == [migrated.id]
    ]
    assert len(salary_events) == 1
    assert salary_events[0].metadata["profession"] == "Profissão legada"
    assert salary_events[0].metadata["salary_cents"] == 1_200
    await resumed.stop()
