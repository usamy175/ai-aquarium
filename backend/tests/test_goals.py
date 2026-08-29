from pathlib import Path

import pytest

from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import (
    ActionDecisionEvaluation,
    ActionType,
    AgentState,
    DecisionEvaluation,
    EventType,
    PersonalGoal,
    PersonalGoalEndReason,
    PersonalGoalStatus,
    PersonalGoalType,
    Personality,
    WorldTime,
)
from ai_aquarium.goals import GoalParameters, PersonalGoalSystem
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.personality import generate_personalities
from ai_aquarium.simulation import SimulationEngine
from ai_aquarium.world import create_agents, create_locations


def make_agent(
    agent_id: str = "goal-agent",
    *,
    hunger: float = 20,
    energy: float = 90,
    money_cents: int = 7_200,
    personality: Personality | None = None,
) -> AgentState:
    return AgentState(
        id=agent_id,
        name="Objetivo",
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
        food_units=1,
        personality=personality or Personality(),
    )


def active_goal(
    goal_type: PersonalGoalType,
    *,
    progress: float = 0,
    target: float = 10,
    started_at: float = 0,
    minimum_duration_until: float | None = None,
    last_progress_at: float = 0,
) -> PersonalGoal:
    return PersonalGoal(
        id="goal-controlled-1",
        type=goal_type,
        started_at=started_at,
        updated_at=started_at,
        minimum_duration_until=(
            started_at
            if minimum_duration_until is None
            else minimum_duration_until
        ),
        deadline_at=40 * 24 * 60,
        last_progress_at=last_progress_at,
        progress=progress,
        target=target,
    )


def decision_context(*, work_available: bool = True) -> DecisionContext:
    return DecisionContext(
        world_time=WorldTime(day=2, hour=9, minute=0, total_minutes=1_980),
        food_available=True,
        can_afford_food=True,
        work_available=work_available,
        work_urgency=0.85 if work_available else 0,
        food_package_price_cents=3_000,
        decision_seed=2026,
        social_target_id="partner",
        social_opportunity_score=0.85,
        social_distance_score=0.9,
        social_affinity_score=0.5,
        social_novelty_score=1.0,
    )


def candidate(
    agent: AgentState,
    action: ActionType,
    *,
    work_available: bool = True,
) -> tuple[DecisionEvaluation, ActionDecisionEvaluation]:
    evaluation = UtilityDecisionEngine().evaluate(
        agent,
        decision_context(work_available=work_available),
    )
    return evaluation, next(item for item in evaluation.actions if item.action == action)


def test_financial_goal_adds_moderate_explainable_work_bonus() -> None:
    without_goal = make_agent()
    with_goal = without_goal.model_copy(deep=True)
    with_goal.personal_goal = active_goal(
        PersonalGoalType.BUILD_SAVINGS,
        progress=7_200,
        target=12_000,
    )

    _, plain_work = candidate(without_goal, ActionType.WORK)
    _, goal_work = candidate(with_goal, ActionType.WORK)

    assert plain_work.goal_adjustment == 0
    assert goal_work.goal_adjustment == pytest.approx(0.06)
    assert goal_work.score == pytest.approx(plain_work.score + 0.06)
    assert goal_work.base_score == plain_work.base_score
    assert goal_work.personality_adjustment == plain_work.personality_adjustment
    assert goal_work.mood_adjustment == plain_work.mood_adjustment


def test_goal_influence_never_overrides_critical_survival() -> None:
    plain = make_agent(hunger=95)
    saving = plain.model_copy(deep=True)
    saving.personal_goal = active_goal(
        PersonalGoalType.BUILD_SAVINGS,
        progress=7_200,
        target=12_000,
    )

    plain_evaluation, _ = candidate(plain, ActionType.WORK)
    saving_evaluation, saving_work = candidate(saving, ActionType.WORK)

    assert plain_evaluation.chosen_action == ActionType.EAT
    assert saving_evaluation.chosen_action == ActionType.EAT
    assert saving_work.goal_adjustment == 0
    assert saving_work.goal_scale == 0


def test_social_goal_only_raises_existing_social_candidate() -> None:
    agent = make_agent()
    agent.personal_goal = active_goal(
        PersonalGoalType.EXPLORE_SOCIAL_NETWORK,
        target=5,
    )

    _, socialize = candidate(agent, ActionType.SOCIALIZE, work_available=False)
    _, work = candidate(agent, ActionType.WORK, work_available=False)

    assert socialize.goal_adjustment == pytest.approx(0.045)
    assert work.available is False
    assert work.goal_adjustment == 0


def test_completion_and_abandonment_are_idempotent_and_delayed() -> None:
    system = PersonalGoalSystem(2026)
    agent = make_agent()
    agent.personal_goal = active_goal(
        PersonalGoalType.WORK_STABILITY,
        target=1,
    )

    completed = system.record_event(
        agent,
        EventType.SALARY_RECEIVED,
        world_minutes=100,
    )
    duplicate = system.record_event(
        agent,
        EventType.SALARY_RECEIVED,
        world_minutes=101,
    )

    assert completed is not None
    assert completed.event_type == EventType.GOAL_COMPLETED
    assert duplicate is None
    assert agent.personal_goal is not None
    assert agent.personal_goal.status == PersonalGoalStatus.COMPLETED
    assert agent.goal_available_at == 100 + 2 * 24 * 60

    stalled = make_agent("stalled")
    stalled.personal_goal = active_goal(
        PersonalGoalType.SOCIAL_CONNECTION,
        started_at=0,
        minimum_duration_until=4 * 24 * 60,
        last_progress_at=0,
    )
    abandoned = system.advance(
        stalled,
        [],
        world_minutes=7 * 24 * 60,
        elapsed_minutes=5,
    )
    assert abandoned is not None
    assert abandoned.event_type == EventType.GOAL_ABANDONED
    assert abandoned.goal.end_reason == PersonalGoalEndReason.STALLED


def test_goal_selection_is_deterministic_contextual_and_not_uniform() -> None:
    locations = create_locations()
    first = create_agents(2026, locations)
    second = create_agents(2026, locations)
    profiles = generate_personalities(2026, [agent.id for agent in first])
    for agent in first + second:
        agent.personality = profiles[agent.id]

    def select(agents: list[AgentState]) -> list[PersonalGoalType]:
        system = PersonalGoalSystem(2026)
        selected: list[PersonalGoalType] = []
        for agent in agents:
            transition = system.advance(
                agent,
                [],
                world_minutes=2_000,
                elapsed_minutes=5,
            )
            assert transition is not None
            selected.append(transition.goal.type)
        return selected

    first_selection = select(first)
    second_selection = select(second)

    assert first_selection == second_selection
    assert len(set(first_selection)) >= 2


def test_completed_goal_does_not_oscillate_or_repeat_during_cooldown() -> None:
    parameters = GoalParameters(
        replacement_delay_minutes=100,
        repeat_cooldown_minutes=1_000,
    )
    system = PersonalGoalSystem(99, parameters)
    agent = make_agent()
    agent.personal_goal = active_goal(
        PersonalGoalType.WORK_STABILITY,
        target=1,
    )
    completed = system.record_event(
        agent,
        EventType.SALARY_RECEIVED,
        world_minutes=10,
    )
    assert completed is not None

    assert system.advance(
        agent,
        [],
        world_minutes=109,
        elapsed_minutes=5,
    ) is None
    replacement = system.advance(
        agent,
        [],
        world_minutes=110,
        elapsed_minutes=5,
    )
    assert replacement is not None
    assert replacement.event_type == EventType.GOAL_STARTED
    assert replacement.goal.type != PersonalGoalType.WORK_STABILITY
    assert agent.goal_selection_count == 1


@pytest.mark.asyncio
async def test_goal_progress_and_terminal_event_survive_restart_once(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'goal-restart.db').as_posix()}"
    settings = Settings(database_url=database_url, save_interval_seconds=999)
    engine = SimulationEngine(settings, WorldRepository(database_url))
    agent = engine.agents[0]
    agent.personal_goal = active_goal(
        PersonalGoalType.WORK_STABILITY,
        progress=3,
        target=4,
        started_at=engine.clock.total_minutes,
        last_progress_at=engine.clock.total_minutes,
    )
    agent.goal_selection_count = 2
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(database_url))
    loaded = resumed.agents[0]
    assert loaded.personal_goal == agent.personal_goal
    assert loaded.goal_selection_count == 2

    resumed._record_goal_event(loaded, EventType.SALARY_RECEIVED)
    resumed._record_goal_event(loaded, EventType.SALARY_RECEIVED)
    completed_events = [
        event
        for event in resumed.events
        if event.type == EventType.GOAL_COMPLETED and event.agent_ids == [loaded.id]
    ]
    assert len(completed_events) == 1
    assert loaded.personal_goal is not None
    assert loaded.personal_goal.status == PersonalGoalStatus.COMPLETED
    await resumed.stop()
