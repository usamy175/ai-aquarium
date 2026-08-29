from pathlib import Path

import pytest

from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import (
    ActionType,
    AgentState,
    EventType,
    Personality,
    WorldTime,
)
from ai_aquarium.mood import (
    MoodCause,
    MoodParameters,
    advance_mood,
    apply_mood_stimulus,
    conversation_mood_stimulus,
    stimulus_for_event,
)
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


def make_agent(
    *,
    mood: float = 0,
    hunger: float = 20,
    energy: float = 90,
    personality: Personality | None = None,
) -> AgentState:
    return AgentState(
        id="mood-agent",
        name="Humor",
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
        mood=mood,
        personality=personality or Personality(),
    )


def social_context(*, opportunity: float = 0.9) -> DecisionContext:
    return DecisionContext(
        world_time=WorldTime(day=2, hour=18, minute=0, total_minutes=2_520),
        food_available=True,
        can_afford_food=True,
        work_available=False,
        work_urgency=0,
        food_package_price_cents=3_600,
        decision_seed=2026,
        social_target_id="partner",
        social_opportunity_score=opportunity,
        social_distance_score=0.9,
        social_affinity_score=0.5,
        social_novelty_score=1.0,
    )


def candidate_score(agent: AgentState, action: ActionType) -> tuple[float, float]:
    evaluation = UtilityDecisionEngine().evaluate(agent, social_context())
    candidate = next(item for item in evaluation.actions if item.action == action)
    assert candidate.score is not None
    return candidate.score, candidate.mood_adjustment


def test_mood_recovery_uses_simulated_time_and_is_chunk_independent() -> None:
    policy = MoodParameters(half_life_minutes=720)
    direct = make_agent(mood=-80)
    chunked = direct.model_copy(deep=True)

    advance_mood(direct, 720, policy)
    for minute in (180, 360, 540, 720):
        advance_mood(chunked, minute, policy)

    assert direct.mood == pytest.approx(-40)
    assert chunked.mood == pytest.approx(direct.mood)
    advance_mood(direct, 2_160, policy)
    assert direct.mood == pytest.approx(-10)


def test_mood_stimuli_are_bounded_deterministic_and_centralized() -> None:
    positive = make_agent(mood=99)
    negative = make_agent(mood=-99)

    up = apply_mood_stimulus(
        positive,
        delta=10,
        cause=MoodCause.FRIENDSHIP_FORMED,
        source_event_type=EventType.FRIENDSHIP_FORMED,
        world_minutes=0,
    )
    down = apply_mood_stimulus(
        negative,
        delta=-10,
        cause=MoodCause.RIVALRY_FORMED,
        source_event_type=EventType.RIVALRY_FORMED,
        world_minutes=0,
    )

    assert positive.mood == 100
    assert negative.mood == -100
    assert up.applied_delta == 1
    assert down.applied_delta == -1
    assert conversation_mood_stimulus(1.49) is None
    assert conversation_mood_stimulus(1.5) == (
        MoodCause.CONVERSATION_POSITIVE,
        3.0,
    )
    assert stimulus_for_event(EventType.HUNGER_HIGH) == (
        MoodCause.HUNGER_HIGH,
        -6.0,
    )
    assert stimulus_for_event(EventType.SALARY_RECEIVED) is None


def test_mood_adjusts_behavior_moderately_and_yields_to_survival() -> None:
    positive_social, positive_adjustment = candidate_score(
        make_agent(mood=80), ActionType.SOCIALIZE
    )
    negative_social, negative_adjustment = candidate_score(
        make_agent(mood=-80), ActionType.SOCIALIZE
    )
    negative_rest, rest_adjustment = candidate_score(
        make_agent(mood=-80), ActionType.REST
    )

    assert positive_social > negative_social
    assert 0 < positive_adjustment <= 0.05
    assert -0.05 <= negative_adjustment < 0
    assert negative_rest > 0
    assert 0 < rest_adjustment <= 0.03

    critical = make_agent(mood=100, hunger=95, energy=90)
    _, critical_adjustment = candidate_score(critical, ActionType.SOCIALIZE)
    assert critical_adjustment == 0
    assert UtilityDecisionEngine().select(critical, social_context()) == ActionType.EAT


def test_negative_mood_changes_behavior_then_recovers_to_baseline() -> None:
    agent = make_agent(
        mood=-75,
        personality=Personality(sociability=60),
    )
    engine = UtilityDecisionEngine()
    controlled_context = social_context(opportunity=1.0)
    negative_decision = engine.evaluate(agent, controlled_context)
    negative_social = next(
        item
        for item in negative_decision.actions
        if item.action == ActionType.SOCIALIZE
    )

    advance_mood(agent, 4 * 720)
    recovered_decision = engine.evaluate(agent, controlled_context)
    recovered_social = next(
        item
        for item in recovered_decision.actions
        if item.action == ActionType.SOCIALIZE
    )

    assert agent.mood == pytest.approx(-4.6875)
    assert negative_social.mood_adjustment < recovered_social.mood_adjustment == 0
    assert recovered_social.score is not None
    assert negative_social.score is not None
    assert recovered_social.score > negative_social.score
    assert negative_decision.chosen_action == ActionType.WANDER
    assert recovered_decision.chosen_action == ActionType.SOCIALIZE


@pytest.mark.asyncio
async def test_mood_persists_across_restart_and_passive_decay_emits_no_event(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'mood-restart.db').as_posix()}"
    settings = Settings(database_url=database_url, save_interval_seconds=999)
    engine = SimulationEngine(settings, WorldRepository(database_url))
    agent = engine.agents[0]
    agent.mood = -48
    agent.mood_updated_at = engine.clock.total_minutes
    saved_at = engine.clock.total_minutes
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(database_url))
    loaded = resumed.agents[0]
    initial_sequence = resumed.event_factory.sequence

    assert loaded.mood == -48
    assert loaded.mood_updated_at == saved_at
    advance_mood(loaded, saved_at + 720, resumed.mood_parameters)
    assert loaded.mood == pytest.approx(-24)
    assert all(
        event.type != EventType.MOOD_CHANGED
        for event in resumed.events
        if event.sequence > initial_sequence
    )
    await resumed.stop()


@pytest.mark.asyncio
async def test_meaningful_need_crossing_emits_structured_mood_change(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'mood-event.db').as_posix()}"
    settings = Settings(
        database_url=database_url,
        save_interval_seconds=999,
        minutes_per_real_second=1,
        hunger_increase_per_sim_minute=1,
        energy_decrease_per_sim_minute=0,
    )
    engine = SimulationEngine(settings, WorldRepository(database_url))
    agent = engine.agents[0]
    agent.hunger = 74.5

    snapshot = await engine.step(1)
    mood_event = next(
        event
        for event in snapshot.events
        if event.type == EventType.MOOD_CHANGED and event.agent_ids[0] == agent.id
    )

    assert agent.mood == -6
    assert mood_event.metadata["cause"] == MoodCause.HUNGER_HIGH.value
    assert mood_event.metadata["source_event_type"] == EventType.HUNGER_HIGH.value
    assert mood_event.metadata["applied_delta"] == -6
    await engine.stop()
