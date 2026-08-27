from pathlib import Path

import pytest
from pydantic import ValidationError

from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import (
    ActionType,
    AgentState,
    Personality,
    PersonalityTrait,
    WorldTime,
)
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.personality import generate_personalities
from ai_aquarium.simulation import SimulationEngine
from ai_aquarium.world import create_agents, create_locations


def make_agent(personality: Personality, *, energy: float = 90) -> AgentState:
    return AgentState(
        id="counterfactual-agent",
        name="Contrafactual",
        age=30,
        x=100,
        y=100,
        target_x=100,
        target_y=100,
        speed=25,
        color="#fff",
        activity="Passeando",
        home_id="home-1",
        hunger=20,
        energy=energy,
        money_cents=7_200,
        food_units=1,
        personality=personality,
    )


def work_context(*, total_minutes: float = 420) -> DecisionContext:
    return DecisionContext(
        world_time=WorldTime(
            day=1,
            hour=7,
            minute=int(total_minutes) % 60,
            total_minutes=total_minutes,
        ),
        food_available=True,
        can_afford_food=True,
        work_available=True,
        work_urgency=0.65,
        food_package_price_cents=3_600,
        decision_seed=2026,
    )


def test_seeded_personality_is_deterministic_bounded_and_diverse() -> None:
    agents = create_agents(2026, create_locations())
    repeated = create_agents(2026, create_locations())
    different = create_agents(2027, create_locations())

    assert [agent.personality for agent in agents] == [
        agent.personality for agent in repeated
    ]
    assert [agent.personality for agent in agents] != [
        agent.personality for agent in different
    ]
    for trait in PersonalityTrait:
        values = [getattr(agent.personality, trait.value) for agent in agents]
        assert all(0 <= value <= 100 for value in values)
        assert len(set(values)) >= 8
        assert max(values) - min(values) >= 50
        assert 40 <= sum(values) / len(values) <= 60


@pytest.mark.parametrize("value", [-1, 101])
def test_personality_traits_reject_values_outside_domain(value: int) -> None:
    with pytest.raises(ValidationError):
        Personality(sociability=value)


def test_personality_counterfactual_changes_close_work_decision() -> None:
    conscientious = make_agent(
        Personality(
            sociability=50,
            ambition=82,
            responsibility=82,
            impulsivity=20,
            generosity=50,
        )
    )
    spontaneous = make_agent(
        Personality(
            sociability=50,
            ambition=18,
            responsibility=18,
            impulsivity=82,
            generosity=50,
        )
    )
    engine = UtilityDecisionEngine()

    conscientious_result = engine.evaluate(conscientious, work_context())
    spontaneous_result = engine.evaluate(spontaneous, work_context())
    conscientious_work = next(
        item
        for item in conscientious_result.actions
        if item.action == ActionType.WORK
    )
    spontaneous_work = next(
        item for item in spontaneous_result.actions if item.action == ActionType.WORK
    )

    assert conscientious_work.base_score == pytest.approx(
        spontaneous_work.base_score
    )
    assert conscientious_work.personality_adjustment > 0
    assert spontaneous_work.personality_adjustment < 0
    assert conscientious_result.chosen_action == ActionType.WORK
    assert spontaneous_result.chosen_action == ActionType.WANDER


def test_critical_survival_suppresses_personality_counterfactual() -> None:
    profiles = [
        Personality(ambition=82, responsibility=82, impulsivity=20),
        Personality(ambition=18, responsibility=18, impulsivity=82),
    ]
    results = [
        UtilityDecisionEngine().evaluate(
            make_agent(profile, energy=5), work_context()
        )
        for profile in profiles
    ]

    assert {result.chosen_action for result in results} == {ActionType.SLEEP}
    for result in results:
        for action in result.actions:
            if action.available:
                assert action.personality_scale == 0
                assert action.personality_adjustment == 0
                assert action.personality_modifiers == []


def test_personality_explanation_is_bounded_and_semantic() -> None:
    agent = make_agent(
        Personality(
            sociability=82,
            ambition=82,
            responsibility=82,
            impulsivity=82,
            generosity=82,
        )
    )

    result = UtilityDecisionEngine().evaluate(agent, work_context())

    for action in result.actions:
        if not action.available:
            continue
        assert action.base_score is not None
        assert action.score is not None
        assert 0 <= action.base_score <= 1
        assert 0 <= action.score <= 1
        assert -0.25 <= action.personality_adjustment <= 0.25
        assert sum(
            modifier.effect for modifier in action.personality_modifiers
        ) == pytest.approx(action.personality_adjustment)
        assert {
            modifier.trait for modifier in action.personality_modifiers
        }.isdisjoint(
            {PersonalityTrait.SOCIABILITY, PersonalityTrait.GENEROSITY}
        )


def test_impulsivity_is_seeded_and_low_impulsivity_is_temporally_stable() -> None:
    agent = make_agent(Personality(ambition=50, responsibility=50, impulsivity=18))
    engine = UtilityDecisionEngine()

    first = engine.evaluate(agent, work_context(total_minutes=420))
    repeated = engine.evaluate(agent, work_context(total_minutes=420))
    next_minute = engine.evaluate(agent, work_context(total_minutes=421))

    assert first == repeated
    assert first.chosen_action == next_minute.chosen_action


def test_high_impulsivity_varies_deterministically_between_close_choices() -> None:
    agent = make_agent(Personality(impulsivity=82))
    engine = UtilityDecisionEngine()

    first = engine.evaluate(agent, work_context(total_minutes=420))
    next_minute = engine.evaluate(agent, work_context(total_minutes=421))

    assert first != next_minute
    assert engine.evaluate(agent, work_context(total_minutes=420)) == first


def test_inactive_social_traits_do_not_change_current_action_scores() -> None:
    reserved = make_agent(Personality(sociability=18, generosity=18))
    social = make_agent(Personality(sociability=82, generosity=82))
    engine = UtilityDecisionEngine()

    assert engine.evaluate(reserved, work_context()) == engine.evaluate(
        social, work_context()
    )


@pytest.mark.asyncio
async def test_personality_survives_engine_restart(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'personality.db').as_posix()}"
    settings = Settings(database_url=database_url, save_interval_seconds=999)
    engine = SimulationEngine(settings, WorldRepository(database_url))
    profiles_before = {
        agent.id: agent.personality for agent in engine.agents
    }
    await engine.step(1)
    await engine.stop()

    resumed = SimulationEngine(settings, WorldRepository(database_url))

    assert {agent.id: agent.personality for agent in resumed.agents} == profiles_before
    await resumed.stop()


def test_generator_is_independent_of_input_order() -> None:
    agent_ids = ["agent-03", "agent-01", "agent-02"]

    assert generate_personalities(77, agent_ids) == generate_personalities(
        77, list(reversed(agent_ids))
    )
