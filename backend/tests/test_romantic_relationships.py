from collections import Counter
from pathlib import Path

import pytest

from ai_aquarium.clock import WorldClock
from ai_aquarium.domain import (
    AgentState,
    EventType,
    RelationshipState,
    RomanticInterest,
    RomanticInterestState,
    RomanticRelationship,
    RomanticRelationshipState,
    SocialMemory,
    SocialMemoryType,
    SocialRelationship,
)
from ai_aquarium.events import EventFactory
from ai_aquarium.mood import apply_mood_stimulus, stimulus_for_event
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.romantic_relationships import RomanticRelationshipSystem
from ai_aquarium.social import SocialSystem

DAY = 24 * 60.0


def make_agent(agent_id: str, *, x: float = 100.0) -> AgentState:
    return AgentState(
        id=agent_id,
        name=agent_id.title(),
        age=30,
        x=x,
        y=100,
        target_x=x,
        target_y=100,
        speed=25,
        color="#fff",
        activity="Passeando",
        home_id="home-1",
        hunger=20,
        energy=90,
        money_cents=7_200,
        food_units=1,
    )


def add_memories(
    first: AgentState,
    second: AgentState,
    *,
    count: int,
    delta: float,
    start_at: float = DAY,
) -> None:
    for index in range(count):
        timestamp = start_at + index * DAY
        interaction_id = f"history-{first.id}-{second.id}-{index}"
        for agent, other in ((first, second), (second, first)):
            agent.social_memories.append(
                SocialMemory(
                    id=f"memory-{agent.id}-{interaction_id}",
                    other_agent_id=other.id,
                    world_timestamp=timestamp,
                    affinity_delta=delta,
                    significance=60,
                )
            )


def make_interest(
    source_id: str,
    target_id: str,
    *,
    attraction: float = 45.0,
    state: RomanticInterestState = RomanticInterestState.INTERESTED,
    mutual_started_at: float | None = DAY,
) -> RomanticInterest:
    return RomanticInterest(
        source_agent_id=source_id,
        target_agent_id=target_id,
        attraction=attraction,
        state=state,
        interaction_count=20,
        first_interaction_at=DAY,
        last_interaction_at=19 * DAY,
        state_changed_at=DAY,
        mutual_interest_started_at=mutual_started_at,
        last_compatibility=0.7,
        last_recent_consistency=1.0,
    )


def make_social_relationship(
    first_id: str,
    second_id: str,
    *,
    affinity: float = 20.0,
    state: RelationshipState = RelationshipState.NEUTRAL,
) -> SocialRelationship:
    return SocialRelationship(
        agent_a=min(first_id, second_id),
        agent_b=max(first_id, second_id),
        affinity=affinity,
        interaction_count=20,
        state=state,
        first_interaction_at=DAY,
        last_interaction_at=19 * DAY,
        last_interaction_id="social-history-20",
    )


def form_relationship(
    system: RomanticRelationshipSystem,
    first: AgentState,
    second: AgentState,
    *,
    world_minutes: float = 20 * DAY,
    interaction_id: str = "forming",
) -> RomanticRelationship:
    outcome = system.record_conversation(
        first,
        second,
        make_social_relationship(first.id, second.id),
        make_interest(first.id, second.id),
        make_interest(second.id, first.id),
        interaction_id=interaction_id,
        world_minutes=world_minutes,
        mood_component=0.2,
    )
    assert outcome.transition is not None
    assert outcome.transition.current_state == RomanticRelationshipState.DATING
    return outcome.relationship


def test_recent_mutual_interest_does_not_immediately_start_relationship() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    add_memories(first, second, count=8, delta=2.0)
    system = RomanticRelationshipSystem()

    outcome = system.record_conversation(
        first,
        second,
        make_social_relationship(first.id, second.id),
        make_interest(first.id, second.id, mutual_started_at=19 * DAY),
        make_interest(second.id, first.id, mutual_started_at=19 * DAY),
        interaction_id="too-soon",
        world_minutes=20 * DAY,
        mood_component=0.2,
    )

    assert outcome.transition is None
    assert outcome.relationship.state == RomanticRelationshipState.NONE


def test_persistent_mutual_interest_and_positive_history_can_start_dating() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    add_memories(first, second, count=8, delta=2.0)

    relationship = form_relationship(
        RomanticRelationshipSystem(), first, second
    )

    assert relationship.state == RomanticRelationshipState.DATING
    assert relationship.stability >= 60
    assert relationship.relationship_count == 1


def test_strong_unilateral_interest_cannot_start_relationship() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    add_memories(first, second, count=8, delta=2.0)
    system = RomanticRelationshipSystem()

    outcome = system.record_conversation(
        first,
        second,
        make_social_relationship(first.id, second.id),
        make_interest(first.id, second.id, attraction=70),
        make_interest(
            second.id,
            first.id,
            attraction=10,
            state=RomanticInterestState.NONE,
            mutual_started_at=None,
        ),
        interaction_id="unilateral",
        world_minutes=30 * DAY,
        mood_component=0.3,
    )

    assert outcome.relationship.state == RomanticRelationshipState.NONE
    assert outcome.transition is None


def test_rivals_cannot_start_relationship_despite_mutual_interest() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    add_memories(first, second, count=8, delta=2.0)
    system = RomanticRelationshipSystem()

    outcome = system.record_conversation(
        first,
        second,
        make_social_relationship(
            first.id,
            second.id,
            affinity=18,
            state=RelationshipState.RIVAL,
        ),
        make_interest(first.id, second.id, attraction=70),
        make_interest(second.id, first.id, attraction=70),
        interaction_id="rivals-cannot-date",
        world_minutes=30 * DAY,
        mood_component=0.3,
    )

    assert outcome.relationship.state == RomanticRelationshipState.NONE
    assert outcome.transition is None


def test_agent_already_dating_cannot_start_second_relationship() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    third = make_agent("agent-c")
    add_memories(second, third, count=8, delta=2.0)
    active = RomanticRelationship(
        agent_a=first.id,
        agent_b=second.id,
        state=RomanticRelationshipState.DATING,
        stability=70,
        started_at=DAY,
        relationship_count=1,
    )
    system = RomanticRelationshipSystem(relationships=[active])

    outcome = system.record_conversation(
        second,
        third,
        make_social_relationship(second.id, third.id),
        make_interest(second.id, third.id),
        make_interest(third.id, second.id),
        interaction_id="blocked-second-relationship",
        world_minutes=30 * DAY,
        mood_component=0.2,
    )

    assert outcome.relationship.state == RomanticRelationshipState.NONE
    assert system.active_partner(second.id) == first.id
    assert system.active_partner(third.id) is None


def test_constructor_rejects_overlapping_active_relationships() -> None:
    with pytest.raises(ValueError, match="multiple active"):
        RomanticRelationshipSystem(
            relationships=[
                RomanticRelationship(
                    agent_a="agent-a",
                    agent_b="agent-b",
                    state=RomanticRelationshipState.DATING,
                    stability=60,
                    started_at=DAY,
                ),
                RomanticRelationship(
                    agent_a="agent-b",
                    agent_b="agent-c",
                    state=RomanticRelationshipState.DATING,
                    stability=60,
                    started_at=DAY,
                ),
            ]
        )


def test_repository_rejects_overlapping_active_relationships(
    tmp_path: Path,
) -> None:
    agents = [make_agent("agent-a"), make_agent("agent-b"), make_agent("agent-c")]
    relationships = [
        RomanticRelationship(
            agent_a="agent-a",
            agent_b="agent-b",
            state=RomanticRelationshipState.DATING,
            stability=60,
            started_at=DAY,
        ),
        RomanticRelationship(
            agent_a="agent-b",
            agent_b="agent-c",
            state=RomanticRelationshipState.DATING,
            stability=60,
            started_at=DAY,
        ),
    ]
    repository = WorldRepository(
        f"sqlite:///{(tmp_path / 'dating-overlap.db').as_posix()}"
    )

    with pytest.raises(ValueError, match="multiple active"):
        repository.save(
            seed=2026,
            total_minutes=DAY,
            event_sequence=0,
            agents=agents,
            new_events=[],
            romantic_relationships=relationships,
        )
    assert repository.load() is None
    repository.close()


def test_healthy_relationship_survives_one_bad_interaction() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    add_memories(first, second, count=1, delta=-3.0, start_at=29 * DAY)
    active = RomanticRelationship(
        agent_a=first.id,
        agent_b=second.id,
        state=RomanticRelationshipState.DATING,
        stability=75,
        started_at=DAY,
        last_interaction_at=28 * DAY,
        relationship_count=1,
    )
    system = RomanticRelationshipSystem(relationships=[active])

    outcome = system.record_conversation(
        first,
        second,
        make_social_relationship(first.id, second.id, affinity=8),
        make_interest(first.id, second.id, attraction=42),
        make_interest(second.id, first.id, attraction=41),
        interaction_id="one-bad-conversation",
        world_minutes=30 * DAY,
        mood_component=-0.3,
    )

    assert outcome.relationship.state == RomanticRelationshipState.DATING
    assert outcome.transition is None
    assert outcome.relationship.stability >= 69


def test_long_artificial_trajectory_forms_deteriorates_and_ends() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    third = make_agent("agent-c", x=110)
    add_memories(first, second, count=8, delta=2.0)
    system = RomanticRelationshipSystem()
    formed = form_relationship(system, first, second)
    assert formed.state == RomanticRelationshipState.DATING

    first.social_memories = []
    second.social_memories = []
    add_memories(first, second, count=8, delta=-3.0, start_at=30 * DAY)
    weak_first = make_interest(
        first.id,
        second.id,
        attraction=15,
        state=RomanticInterestState.NONE,
        mutual_started_at=None,
    )
    weak_second = make_interest(
        second.id,
        first.id,
        attraction=14,
        state=RomanticInterestState.NONE,
        mutual_started_at=None,
    )
    hostile = make_social_relationship(
        first.id,
        second.id,
        affinity=-18,
        state=RelationshipState.RIVAL,
    )
    transition = None
    for index in range(8):
        outcome = system.record_conversation(
            first,
            second,
            hostile,
            weak_first,
            weak_second,
            interaction_id=f"deterioration-{index}",
            world_minutes=(42 + index) * DAY,
            mood_component=-0.35,
        )
        transition = outcome.transition or transition
        if outcome.relationship.state == RomanticRelationshipState.NONE:
            break

    assert transition is not None
    assert transition.current_state == RomanticRelationshipState.NONE
    assert system.active_partner(first.id) is None
    assert system.active_partner(second.id) is None
    assert first.current_action.value == "WANDER"
    assert second.current_action.value == "WANDER"

    social = SocialSystem(2026)
    opportunity = social.choose_partner(
        first,
        [first, second, third],
        world_minutes=60 * DAY,
        world_hour=12,
    )
    assert opportunity is not None


def test_relationship_lifecycle_creates_structured_memories_and_mood() -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    social = SocialSystem(2026)

    social.remember_romantic_transition(
        first,
        second,
        event_type=SocialMemoryType.ROMANTIC_RELATIONSHIP_STARTED,
        interaction_id="relationship-started",
        world_minutes=20 * DAY,
        significance=85,
    )
    social.remember_romantic_transition(
        first,
        second,
        event_type=SocialMemoryType.ROMANTIC_RELATIONSHIP_ENDED,
        interaction_id="relationship-ended",
        world_minutes=50 * DAY,
        significance=90,
    )

    for agent in (first, second):
        assert [memory.event_type for memory in agent.social_memories] == [
            SocialMemoryType.ROMANTIC_RELATIONSHIP_ENDED,
            SocialMemoryType.ROMANTIC_RELATIONSHIP_STARTED,
        ]
        assert [memory.significance for memory in agent.social_memories] == [90, 85]

    started_stimulus = stimulus_for_event(EventType.ROMANTIC_RELATIONSHIP_STARTED)
    ended_stimulus = stimulus_for_event(EventType.ROMANTIC_RELATIONSHIP_ENDED)
    assert started_stimulus is not None
    assert ended_stimulus is not None
    started_cause, started_delta = started_stimulus
    ended_cause, ended_delta = ended_stimulus
    started_change = apply_mood_stimulus(
        first,
        delta=started_delta,
        cause=started_cause,
        source_event_type=EventType.ROMANTIC_RELATIONSHIP_STARTED,
        world_minutes=20 * DAY,
    )
    ended_change = apply_mood_stimulus(
        second,
        delta=ended_delta,
        cause=ended_cause,
        source_event_type=EventType.ROMANTIC_RELATIONSHIP_ENDED,
        world_minutes=50 * DAY,
    )

    assert started_change.applied_delta == 6.0
    assert ended_change.applied_delta == -8.0


def test_restart_after_formation_keeps_one_relationship_and_event(
    tmp_path: Path,
) -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    add_memories(first, second, count=8, delta=2.0)
    system = RomanticRelationshipSystem()
    relationship = form_relationship(system, first, second)
    interests = [
        make_interest(first.id, second.id),
        make_interest(second.id, first.id),
    ]
    social_relationship = make_social_relationship(first.id, second.id)
    event = EventFactory().create(
        EventType.ROMANTIC_RELATIONSHIP_STARTED,
        world_time=WorldClock(20 * DAY).snapshot(),
        agent_ids=[first.id, second.id],
    )
    repository = WorldRepository(
        f"sqlite:///{(tmp_path / 'dating-start.db').as_posix()}"
    )
    repository.save(
        seed=2026,
        total_minutes=20 * DAY,
        event_sequence=event.sequence,
        agents=[first, second],
        new_events=[event],
        relationships=[social_relationship],
        romantic_interests=interests,
        romantic_relationships=[relationship],
    )
    loaded = repository.load()
    repository.close()

    assert loaded is not None
    assert len(loaded.romantic_relationships) == 1
    assert len(loaded.events) == 1
    resumed = RomanticRelationshipSystem(
        relationships=loaded.romantic_relationships
    )
    duplicate = resumed.record_conversation(
        loaded.agents[0],
        loaded.agents[1],
        loaded.relationships[0],
        loaded.romantic_interests[0],
        loaded.romantic_interests[1],
        interaction_id="forming",
        world_minutes=20 * DAY,
        mood_component=0.2,
    )
    assert not duplicate.applied


def test_restart_after_ending_keeps_one_end_event(tmp_path: Path) -> None:
    first = make_agent("agent-a")
    second = make_agent("agent-b")
    add_memories(first, second, count=8, delta=-3.0)
    interests = [
        make_interest(
            first.id,
            second.id,
            attraction=15,
            state=RomanticInterestState.NONE,
            mutual_started_at=None,
        ),
        make_interest(
            second.id,
            first.id,
            attraction=15,
            state=RomanticInterestState.NONE,
            mutual_started_at=None,
        ),
    ]
    active = RomanticRelationship(
        agent_a=first.id,
        agent_b=second.id,
        state=RomanticRelationshipState.DATING,
        stability=30,
        started_at=DAY,
        last_interaction_at=28 * DAY,
        low_stability_interactions=2,
        relationship_count=1,
    )
    system = RomanticRelationshipSystem(relationships=[active])
    social_relationship = make_social_relationship(
        first.id,
        second.id,
        affinity=-18,
        state=RelationshipState.RIVAL,
    )
    ended = system.record_conversation(
        first,
        second,
        social_relationship,
        interests[0],
        interests[1],
        interaction_id="ending",
        world_minutes=30 * DAY,
        mood_component=-0.35,
    )
    assert ended.transition is not None
    assert ended.relationship.state == RomanticRelationshipState.NONE
    event = EventFactory().create(
        EventType.ROMANTIC_RELATIONSHIP_ENDED,
        world_time=WorldClock(30 * DAY).snapshot(),
        agent_ids=[first.id, second.id],
    )
    repository = WorldRepository(
        f"sqlite:///{(tmp_path / 'dating-end.db').as_posix()}"
    )
    repository.save(
        seed=2026,
        total_minutes=30 * DAY,
        event_sequence=event.sequence,
        agents=[first, second],
        new_events=[event],
        relationships=[social_relationship],
        romantic_interests=interests,
        romantic_relationships=[ended.relationship],
    )
    loaded = repository.load()
    repository.close()

    assert loaded is not None
    assert len(loaded.events) == 1
    resumed = RomanticRelationshipSystem(
        relationships=loaded.romantic_relationships
    )
    duplicate = resumed.record_conversation(
        loaded.agents[0],
        loaded.agents[1],
        loaded.relationships[0],
        loaded.romantic_interests[0],
        loaded.romantic_interests[1],
        interaction_id="ending",
        world_minutes=30 * DAY,
        mood_component=-0.35,
    )
    assert not duplicate.applied


def test_dating_partner_is_preferred_without_exclusivity() -> None:
    initiator = make_agent("agent-a")
    dating = make_agent("agent-b", x=110)
    friend = make_agent("agent-c", x=110)
    neutral = make_agent("agent-d", x=110)
    social = SocialSystem(
        2026,
        relationships=[
            SocialRelationship(
                agent_a=initiator.id,
                agent_b=friend.id,
                state=RelationshipState.FRIEND,
                affinity=0,
            )
        ],
    )
    counts: Counter[str] = Counter()

    for index in range(600):
        opportunity = social.choose_partner(
            initiator,
            [initiator, dating, friend, neutral],
            world_minutes=12 * 60 + index * 180,
            world_hour=12,
            dating_partner_ids={dating.id},
        )
        assert opportunity is not None
        counts[opportunity.target_agent_id] += 1

    assert counts[dating.id] > counts[friend.id] > counts[neutral.id]
    assert counts[dating.id] < 420
    assert all(counts[agent.id] > 0 for agent in (dating, friend, neutral))
