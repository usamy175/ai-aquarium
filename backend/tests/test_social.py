from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import mean

import pytest
from pydantic import ValidationError

from ai_aquarium.clock import WorldClock
from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import (
    ActionStatus,
    ActionType,
    AgentState,
    EventType,
    Personality,
    RelationshipState,
    SocialInteractionPhase,
    SocialMemory,
    SocialRelationship,
    WorldTime,
)
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine
from ai_aquarium.social import (
    SocialOpportunity,
    SocialParameters,
    SocialSystem,
    pair_key,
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


def add_pair_memories(
    first: AgentState,
    second: AgentState,
    deltas: list[float],
    *,
    start_at: float = 10_000,
) -> None:
    for index, delta in enumerate(deltas):
        timestamp = start_at + index * 60
        for agent, other in ((first, second), (second, first)):
            agent.social_memories.append(
                SocialMemory(
                    id=f"memory-{agent.id}-{int(timestamp)}-{index}",
                    other_agent_id=other.id,
                    world_timestamp=timestamp,
                    affinity_delta=delta,
                    significance=50,
                )
            )


def test_conversation_mood_tone_is_symmetric_bounded_and_moderate() -> None:
    def complete_with_mood(mood: float) -> tuple[float, float]:
        first = make_agent("first")
        second = make_agent("second")
        first.mood = mood
        second.mood = mood
        system = SocialSystem(2026)
        interaction = system.reserve(
            first,
            second,
            world_minutes=100,
            location_id="park",
        )
        assert interaction is not None
        assert system.start_conversation(interaction, first, second, 105)
        outcome = system.complete(interaction, first, second, 135)
        return outcome.mood_component, outcome.affinity_delta

    positive_component, positive_delta = complete_with_mood(80)
    negative_component, negative_delta = complete_with_mood(-80)

    assert positive_component == pytest.approx(0.28)
    assert negative_component == pytest.approx(-0.28)
    assert positive_delta >= negative_delta
    assert positive_delta - negative_delta <= 0.75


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


def test_friendship_and_rivalry_require_sustained_history_not_affinity_alone() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    relationship = SocialRelationship(
        agent_a=first.id,
        agent_b=second.id,
        affinity=18,
        interaction_count=2,
        first_interaction_at=0,
    )
    system = SocialSystem(2026, relationships=[relationship])
    add_pair_memories(first, second, [2, 2])

    too_early = system.update_relationship_state(
        relationship,
        first,
        second,
        world_minutes=12_000,
        interaction_id="interaction-2",
    )

    assert too_early is None
    assert relationship.state == RelationshipState.NEUTRAL

    relationship.interaction_count = 6
    add_pair_memories(first, second, [1, 1, 1, 1], start_at=10_200)
    formed = system.update_relationship_state(
        relationship,
        first,
        second,
        world_minutes=12_100,
        interaction_id="interaction-6",
    )

    assert formed is not None
    assert formed.current_state == RelationshipState.FRIEND
    assert relationship.state == RelationshipState.FRIEND
    assert system.update_relationship_state(
        relationship,
        first,
        second,
        world_minutes=12_100,
        interaction_id="interaction-6",
    ) is None

    rival_first = make_agent("agent-c")
    rival_second = make_agent("agent-d")
    rival_relationship = SocialRelationship(
        agent_a=rival_first.id,
        agent_b=rival_second.id,
        affinity=-18,
        interaction_count=6,
        first_interaction_at=0,
    )
    rival_system = SocialSystem(2026, relationships=[rival_relationship])
    add_pair_memories(rival_first, rival_second, [-1, -2, -1, -2, -1, -2])

    formed_rivalry = rival_system.update_relationship_state(
        rival_relationship,
        rival_first,
        rival_second,
        world_minutes=12_100,
        interaction_id="rival-interaction-6",
    )

    assert formed_rivalry is not None
    assert formed_rivalry.current_state == RelationshipState.RIVAL


def test_legacy_relationship_migration_is_conservative_and_idempotent() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    add_pair_memories(first, second, [1, 1, 1, 1, 1, 1], start_at=1_000)
    legacy = SocialRelationship(
        agent_a=first.id,
        agent_b=second.id,
        affinity=14,
        interaction_count=8,
        last_interaction_at=12_000,
        last_interaction_id="legacy-8",
        relationship_version=1,
    )
    system = SocialSystem(2026, relationships=[legacy])

    system.migrate_legacy_relationships([first, second], world_minutes=12_000)
    migrated = system.relationship_between(first.id, second.id)
    first_result = migrated.model_copy(deep=True)
    system.migrate_legacy_relationships([first, second], world_minutes=20_000)

    assert migrated.state == RelationshipState.FRIEND
    assert migrated.relationship_version == 2
    assert migrated.first_interaction_at == 1_000
    assert migrated.state_changed_at == 12_000
    assert migrated == first_result


def test_bonds_use_hysteresis_and_cannot_flip_directly() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    relationship = SocialRelationship(
        agent_a=first.id,
        agent_b=second.id,
        affinity=-12,
        interaction_count=12,
        state=RelationshipState.FRIEND,
        first_interaction_at=0,
        state_changed_at=10_000,
    )
    system = SocialSystem(2026, relationships=[relationship])
    add_pair_memories(first, second, [-1, -1, -1, -1, -1, -1], start_at=12_800)

    dissolved = system.update_relationship_state(
        relationship,
        first,
        second,
        world_minutes=13_200,
        interaction_id="dissolve-friend",
    )

    assert dissolved is not None
    assert dissolved.previous_state == RelationshipState.FRIEND
    assert dissolved.current_state == RelationshipState.NEUTRAL
    assert relationship.state == RelationshipState.NEUTRAL

    formed_rivalry = system.update_relationship_state(
        relationship,
        first,
        second,
        world_minutes=13_260,
        interaction_id="form-rival-later",
    )

    assert formed_rivalry is not None
    assert formed_rivalry.previous_state == RelationshipState.NEUTRAL
    assert formed_rivalry.current_state == RelationshipState.RIVAL

    relationship.affinity = -3
    relationship.state_changed_at = 13_260
    first.social_memories.clear()
    second.social_memories.clear()
    add_pair_memories(first, second, [1, 1, 1, 1, 1, 1], start_at=16_100)
    reconciled = system.update_relationship_state(
        relationship,
        first,
        second,
        world_minutes=16_500,
        interaction_id="end-rivalry",
    )

    assert reconciled is not None
    assert reconciled.current_state == RelationshipState.NEUTRAL


def test_bond_partner_influence_is_moderate_and_never_blocks_contact() -> None:
    initiator = make_agent("agent-a", x=0)
    candidate = make_agent("agent-b", x=50)

    def opportunity(state: RelationshipState) -> SocialOpportunity:
        system = SocialSystem(
            2026,
            relationships=[
                SocialRelationship(
                    agent_a=initiator.id,
                    agent_b=candidate.id,
                    state=state,
                    interaction_count=8,
                    last_interaction_at=0,
                )
            ],
        )
        selected = system.choose_partner(
            initiator,
            [initiator, candidate],
            world_minutes=5_000,
            world_hour=18,
        )
        assert selected is not None
        return selected

    neutral = opportunity(RelationshipState.NEUTRAL)
    friend = opportunity(RelationshipState.FRIEND)
    rival = opportunity(RelationshipState.RIVAL)

    assert friend.score > neutral.score > rival.score
    assert 0 < friend.bond_modifier <= 0.06
    assert -0.04 <= rival.bond_modifier < 0


def test_friend_preference_does_not_monopolize_repeated_partner_choices() -> None:
    initiator = make_agent("agent-a", x=0)
    candidates = [make_agent(f"agent-{suffix}", x=0) for suffix in "bcde"]
    system = SocialSystem(
        2026,
        relationships=[
            SocialRelationship(
                agent_a="agent-a",
                agent_b="agent-b",
                state=RelationshipState.FRIEND,
                affinity=30,
                interaction_count=8,
                last_interaction_at=0,
            ),
            SocialRelationship(
                agent_a="agent-a",
                agent_b="agent-c",
                interaction_count=8,
                last_interaction_at=0,
            ),
            SocialRelationship(
                agent_a="agent-a",
                agent_b="agent-d",
                interaction_count=8,
                last_interaction_at=0,
            ),
            SocialRelationship(
                agent_a="agent-a",
                agent_b="agent-e",
                state=RelationshipState.RIVAL,
                affinity=-20,
                interaction_count=8,
                last_interaction_at=0,
            ),
        ],
    )

    choices: Counter[str] = Counter()
    for index in range(200):
        world_minutes = 5_000 + index * 720
        selected = system.choose_partner(
            initiator,
            [initiator, *candidates],
            world_minutes=world_minutes,
            world_hour=18,
        )
        assert selected is not None
        choices[selected.target_agent_id] += 1
        relationship = system.relationship_between(
            initiator.id, selected.target_agent_id
        )
        relationship.last_interaction_at = world_minutes
        relationship.interaction_count += 1

    assert set(choices) == {candidate.id for candidate in candidates}
    assert max(choices, key=choices.__getitem__) == "agent-b"
    assert choices["agent-b"] < sum(choices.values()) * 0.6
    assert 0 < choices["agent-e"] < min(choices["agent-c"], choices["agent-d"])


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


@pytest.mark.asyncio
async def test_restart_around_friendship_transition_emits_one_event(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'bond-restart.db').as_posix()}"
    settings = Settings(
        database_url=database_url,
        save_interval_seconds=999,
        social_general_cooldown_minutes=0,
        social_pair_cooldown_minutes=0,
    )
    engine = SimulationEngine(settings, WorldRepository(database_url))
    engine.clock = WorldClock(12_100)
    first, second = engine.agents[:2]
    first.x = first.target_x = 100
    first.y = first.target_y = 100
    second.x = second.target_x = 110
    second.y = second.target_y = 100
    relationship = SocialRelationship(
        agent_a=min(first.id, second.id),
        agent_b=max(first.id, second.id),
        affinity=15,
        interaction_count=5,
        first_interaction_at=0,
        last_interaction_at=10_000,
        last_interaction_id="social-previous-5",
    )
    engine.social_system.relationships[pair_key(first.id, second.id)] = relationship
    add_pair_memories(first, second, [1, 1, 1, 1, 1], start_at=9_000)
    interaction = engine.social_system.reserve(
        first,
        second,
        world_minutes=engine.clock.total_minutes,
        location_id="park",
    )
    assert interaction is not None
    assert engine.social_system.start_conversation(
        interaction,
        first,
        second,
        engine.clock.total_minutes,
    )
    await engine.stop()

    before_transition = SimulationEngine(settings, WorldRepository(database_url))
    assert before_transition.social_system.relationship_snapshots()[0].state == (
        RelationshipState.NEUTRAL
    )
    completed = await before_transition.step(6)
    friendship_events = [
        event for event in completed.events if event.type == EventType.FRIENDSHIP_FORMED
    ]
    assert len(friendship_events) == 1
    assert completed.relationships[0].state == RelationshipState.FRIEND
    assert friendship_events[0].metadata["previous_state"] == "NEUTRAL"
    assert friendship_events[0].metadata["current_state"] == "FRIEND"
    assert friendship_events[0].metadata["world_timestamp"] == pytest.approx(
        friendship_events[0].world_time.total_minutes
    )
    await before_transition.stop()

    after_transition = SimulationEngine(settings, WorldRepository(database_url))
    resumed = await after_transition.step(1)
    assert resumed.relationships[0].state == RelationshipState.FRIEND
    assert sum(
        event.type == EventType.FRIENDSHIP_FORMED for event in resumed.events
    ) == 1
    await after_transition.stop()
