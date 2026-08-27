from itertools import combinations
from pathlib import Path
from statistics import mean

import pytest
from pydantic import ValidationError

from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import (
    ActionStatus,
    ActionType,
    AgentState,
    EventType,
    Personality,
    SocialInteractionPhase,
    SocialRelationship,
    WorldTime,
)
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine
from ai_aquarium.social import (
    SocialParameters,
    SocialSystem,
    social_compatibility,
)
from ai_aquarium.world import create_agents, create_locations


def make_agent(
    agent_id: str,
    *,
    x: float = 100,
    y: float = 100,
    personality: Personality | None = None,
    energy: float = 90,
) -> AgentState:
    return AgentState(
        id=agent_id,
        name=agent_id.title(),
        age=30,
        x=x,
        y=y,
        target_x=x,
        target_y=y,
        speed=25,
        color="#fff",
        activity="Passeando",
        home_id="home-1",
        hunger=20,
        energy=energy,
        money_cents=7_200,
        food_units=1,
        personality=personality or Personality(),
    )


def social_context(*, energy: float = 90) -> tuple[AgentState, DecisionContext]:
    agent = make_agent("social-agent", energy=energy)
    context = DecisionContext(
        world_time=WorldTime(
            day=2,
            hour=18,
            minute=0,
            total_minutes=2_520,
        ),
        food_available=True,
        can_afford_food=True,
        work_available=False,
        work_urgency=0,
        food_package_price_cents=3_600,
        decision_seed=2026,
        social_target_id="partner",
        social_opportunity_score=0.9,
        social_distance_score=0.9,
        social_affinity_score=0.5,
        social_novelty_score=1.0,
    )
    return agent, context


def reset_for_social(agent: AgentState) -> None:
    agent.current_action = ActionType.WANDER
    agent.action_status = ActionStatus.MOVING_TO_TARGET
    agent.social_partner_id = None
    agent.social_interaction_id = None
    agent.social_cooldown_until = 0


def test_relationships_are_symmetric_neutral_and_bounded() -> None:
    system = SocialSystem(2026)

    forward = system.relationship_between("agent-a", "agent-b")
    reverse = system.relationship_between("agent-b", "agent-a")

    assert forward == reverse
    assert forward.affinity == 0
    assert forward.interaction_count == 0
    with pytest.raises(ValidationError):
        SocialRelationship(agent_a="agent-a", agent_b="agent-b", affinity=101)
    with pytest.raises(ValidationError):
        SocialRelationship(agent_a="agent-b", agent_b="agent-a")


def test_social_compatibility_is_symmetric_bounded_and_not_only_similarity() -> None:
    first = make_agent(
        "first",
        personality=Personality(
            sociability=82,
            ambition=70,
            responsibility=65,
            impulsivity=35,
            generosity=75,
        ),
    )
    second = make_agent(
        "second",
        personality=Personality(
            sociability=65,
            ambition=45,
            responsibility=72,
            impulsivity=60,
            generosity=68,
        ),
    )
    opposite = make_agent(
        "opposite",
        personality=Personality(
            sociability=5,
            ambition=5,
            responsibility=5,
            impulsivity=95,
            generosity=5,
        ),
    )

    compatible = social_compatibility(first, second)

    assert -1 <= compatible <= 1
    assert compatible == pytest.approx(social_compatibility(second, first))
    assert compatible != social_compatibility(first, opposite)


def test_generated_population_compatibility_is_centered_without_forced_sign() -> None:
    compatibilities = [
        social_compatibility(first, second)
        for seed in range(1, 101)
        for first, second in combinations(
            create_agents(seed, create_locations()),
            2,
        )
    ]

    assert abs(mean(compatibilities)) < 0.02
    assert sum(value > 0 for value in compatibilities) > len(compatibilities) * 0.45
    assert sum(value < 0 for value in compatibilities) > len(compatibilities) * 0.4


def test_partner_selection_is_deterministic_and_uses_history_not_only_distance() -> None:
    initiator = make_agent("agent-a", x=0)
    nearest = make_agent("agent-b", x=10)
    alternative = make_agent("agent-c", x=60)
    system = SocialSystem(
        2026,
        relationships=[
            SocialRelationship(
                agent_a="agent-a",
                agent_b="agent-b",
                affinity=-80,
                interaction_count=10,
                last_interaction_at=0,
            )
        ],
    )

    first = system.choose_partner(
        initiator,
        [initiator, nearest, alternative],
        world_minutes=2_000,
        world_hour=18,
    )
    repeated = system.choose_partner(
        initiator,
        [alternative, nearest, initiator],
        world_minutes=2_000,
        world_hour=18,
    )

    assert first == repeated
    assert first is not None
    assert first.target_agent_id == alternative.id


def test_partner_selection_excludes_cooldown_and_unavailable_agents() -> None:
    initiator = make_agent("agent-a", x=0)
    cooling_down = make_agent("agent-b", x=10)
    unavailable = make_agent("agent-c", x=20)
    unavailable.current_action = ActionType.WORK
    system = SocialSystem(
        2026,
        relationships=[
            SocialRelationship(
                agent_a="agent-a",
                agent_b="agent-b",
                interaction_count=1,
                last_interaction_at=1_900,
            )
        ],
    )

    assert (
        system.choose_partner(
            initiator,
            [initiator, cooling_down, unavailable],
            world_minutes=2_000,
            world_hour=18,
        )
        is None
    )


def test_sociability_changes_social_score_but_not_critical_survival() -> None:
    base_agent, context = social_context()
    social = base_agent.model_copy(
        update={"personality": Personality(sociability=85)}
    )
    reserved = base_agent.model_copy(
        update={"personality": Personality(sociability=20)}
    )
    engine = UtilityDecisionEngine()

    social_result = engine.evaluate(social, context)
    reserved_result = engine.evaluate(reserved, context)
    social_score = next(
        item for item in social_result.actions if item.action == ActionType.SOCIALIZE
    )
    reserved_score = next(
        item for item in reserved_result.actions if item.action == ActionType.SOCIALIZE
    )

    assert social_score.base_score == pytest.approx(reserved_score.base_score)
    assert social_score.score is not None
    assert reserved_score.score is not None
    assert social_score.score - reserved_score.score > 0.15
    assert social_result.chosen_action == ActionType.SOCIALIZE
    assert reserved_result.chosen_action != ActionType.SOCIALIZE

    critical_context_agent, critical_context = social_context(energy=5)
    for sociability in (20, 85):
        critical = critical_context_agent.model_copy(
            update={"personality": Personality(sociability=sociability)}
        )
        result = engine.evaluate(critical, critical_context)
        candidate = next(
            item for item in result.actions if item.action == ActionType.SOCIALIZE
        )
        assert result.chosen_action == ActionType.SLEEP
        assert candidate.personality_scale == 0
        assert candidate.personality_adjustment == 0


def test_conversation_coordinates_participants_and_completion_is_idempotent() -> None:
    first = make_agent(
        "agent-a",
        personality=Personality(
            sociability=100,
            ambition=100,
            responsibility=100,
            impulsivity=38,
            generosity=100,
        ),
    )
    second = make_agent(
        "agent-b",
        x=120,
        personality=Personality(
            sociability=100,
            ambition=100,
            responsibility=100,
            impulsivity=62,
            generosity=100,
        ),
    )
    system = SocialSystem(
        2026,
        parameters=SocialParameters(
            conversation_duration_minutes=10,
            general_cooldown_minutes=0,
            pair_cooldown_minutes=0,
            memory_limit=2,
        ),
    )

    interaction = system.reserve(
        first, second, world_minutes=100, location_id="park"
    )

    assert interaction is not None
    assert first.current_action == second.current_action == ActionType.SOCIALIZE
    assert first.social_partner_id == second.id
    assert second.social_partner_id == first.id
    assert first.social_interaction_id == second.social_interaction_id == interaction.id
    assert system.start_conversation(interaction, first, second, 110)
    assert not system.start_conversation(interaction, first, second, 110)
    assert interaction.phase == SocialInteractionPhase.CONVERSING
    assert system.advance_conversation(interaction, first, second, 120)

    outcome = system.complete(interaction, first, second, 120)
    duplicate = system.complete(interaction, first, second, 120)

    assert outcome.applied
    assert outcome.affinity_delta > 0
    assert not duplicate.applied
    assert system.relationship_between(first.id, second.id).interaction_count == 1
    assert len(first.social_memories) == len(second.social_memories) == 1


def test_affinity_can_decrease_and_memory_retention_is_bounded() -> None:
    first = make_agent(
        "agent-a",
        personality=Personality(
            sociability=0,
            ambition=0,
            responsibility=0,
            impulsivity=0,
            generosity=0,
        ),
    )
    second = make_agent(
        "agent-b",
        personality=Personality(
            sociability=80,
            ambition=100,
            responsibility=100,
            impulsivity=100,
            generosity=0,
        ),
    )
    system = SocialSystem(
        2026,
        parameters=SocialParameters(
            conversation_duration_minutes=10,
            general_cooldown_minutes=0,
            pair_cooldown_minutes=0,
            memory_limit=2,
        ),
    )
    deltas: list[float] = []

    for index in range(3):
        reset_for_social(first)
        reset_for_social(second)
        interaction = system.reserve(
            first,
            second,
            world_minutes=100 + index * 20,
            location_id="park",
        )
        assert interaction is not None
        assert system.start_conversation(
            interaction, first, second, 105 + index * 20
        )
        outcome = system.complete(
            interaction, first, second, 115 + index * 20
        )
        deltas.append(outcome.affinity_delta)

    relationship = system.relationship_between(first.id, second.id)
    assert all(delta < 0 for delta in deltas)
    assert -100 <= relationship.affinity < 0
    assert relationship.interaction_count == 3
    assert len(first.social_memories) == len(second.social_memories) == 2


@pytest.mark.asyncio
async def test_restart_preserves_approach_conversation_and_applies_affinity_once(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'social-restart.db').as_posix()}"
    settings = Settings(
        database_url=database_url,
        save_interval_seconds=999,
        social_general_cooldown_minutes=0,
        social_pair_cooldown_minutes=0,
    )
    engine = SimulationEngine(settings, WorldRepository(database_url))
    first, second = engine.agents[:2]
    first.x = first.target_x = 100
    first.y = first.target_y = 100
    second.x = second.target_x = 120
    second.y = second.target_y = 100
    interaction = engine.social_system.reserve(
        first,
        second,
        world_minutes=engine.clock.total_minutes,
        location_id="park",
    )
    assert interaction is not None
    await engine.stop()

    approaching = SimulationEngine(settings, WorldRepository(database_url))
    assert len(approaching.social_system.active_interactions) == 1
    assert {
        approaching.agents[0].current_action,
        approaching.agents[1].current_action,
    } == {ActionType.SOCIALIZE}
    await approaching.step(1)
    active = next(iter(approaching.social_system.active_interactions.values()))
    assert active.phase == SocialInteractionPhase.CONVERSING
    assert approaching.agents[0].action_status == ActionStatus.IN_PROGRESS
    assert approaching.agents[1].action_status == ActionStatus.IN_PROGRESS
    await approaching.stop()

    conversing = SimulationEngine(settings, WorldRepository(database_url))
    active = next(iter(conversing.social_system.active_interactions.values()))
    assert active.phase == SocialInteractionPhase.CONVERSING
    completed_interaction_id = active.id
    completed = await conversing.step(6)
    assert completed_interaction_id not in conversing.social_system.active_interactions
    assert len(completed.relationships) == 1
    assert completed.relationships[0].interaction_count == 1
    assert len(completed.agents[0].social_memories) == 1
    assert len(completed.agents[1].social_memories) == 1
    assert sum(
        event.type == EventType.CONVERSATION_FINISHED
        for event in completed.events
    ) == 1
    await conversing.stop()

    resumed = SimulationEngine(settings, WorldRepository(database_url))
    assert resumed.social_system.relationship_snapshots()[0].interaction_count == 1
    assert len(resumed.agents[0].social_memories) == 1
    assert len(resumed.agents[1].social_memories) == 1
    await resumed.step(1)
    assert resumed.social_system.relationship_snapshots()[0].interaction_count == 1
    await resumed.stop()
