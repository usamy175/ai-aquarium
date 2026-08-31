from collections import Counter
from pathlib import Path

from ai_aquarium.clock import WorldClock
from ai_aquarium.domain import (
    AgentState,
    EventType,
    Personality,
    RelationshipState,
    RomanticInterest,
    RomanticInterestState,
    SocialMemory,
    SocialRelationship,
)
from ai_aquarium.events import EventFactory
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.romance import (
    RomanticSystem,
    romantic_compatibility,
    romantic_preference_profile,
)
from ai_aquarium.social import SocialSystem
from ai_aquarium.world import create_agents, create_locations

DAY = 24 * 60.0


def make_agent(
    agent_id: str,
    *,
    personality: Personality | None = None,
    hunger: float = 20.0,
    x: float = 100.0,
) -> AgentState:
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
        hunger=hunger,
        energy=90,
        money_cents=7_200,
        food_units=1,
        personality=personality or Personality(),
    )


def append_memory(
    source: AgentState,
    target: AgentState,
    interaction_id: str,
    timestamp: float,
    delta: float,
) -> None:
    source.social_memories.append(
        SocialMemory(
            id=f"memory-{source.id}-{interaction_id}",
            other_agent_id=target.id,
            world_timestamp=timestamp,
            affinity_delta=delta,
            significance=60,
        )
    )


def run_positive_history(
    system: RomanticSystem,
    source: AgentState,
    target: AgentState,
    *,
    state: RelationshipState = RelationshipState.NEUTRAL,
) -> RomanticInterest:
    relationship = SocialRelationship(
        agent_a=min(source.id, target.id),
        agent_b=max(source.id, target.id),
        affinity=28,
        state=state,
        first_interaction_at=DAY,
    )
    for index in range(10):
        timestamp = DAY + index * 2 * DAY
        interaction_id = f"conversation-{index + 1}"
        relationship.interaction_count = index + 1
        relationship.last_interaction_at = timestamp
        relationship.last_interaction_id = interaction_id
        append_memory(source, target, interaction_id, timestamp, 2.0)
        append_memory(target, source, interaction_id, timestamp, 2.0)
        system.record_conversation(
            source,
            target,
            relationship,
            interaction_id=interaction_id,
            world_minutes=timestamp,
            mood_component=0.0,
        )
    return system.interest_between(source.id, target.id)


def test_directional_compatibility_changes_growth_for_the_same_history() -> None:
    seed = 2026
    preference = romantic_preference_profile(seed, "source")
    high_target_personality = Personality(
        sociability=round(preference.sociability),
        ambition=round(preference.ambition),
        responsibility=round(preference.responsibility),
        impulsivity=round(preference.impulsivity),
        generosity=round(preference.generosity),
    )
    low_target_personality = Personality(
        sociability=0 if preference.sociability > 50 else 100,
        ambition=0 if preference.ambition > 50 else 100,
        responsibility=0 if preference.responsibility > 50 else 100,
        impulsivity=0 if preference.impulsivity > 50 else 100,
        generosity=0 if preference.generosity > 50 else 100,
    )
    high_source = make_agent("source")
    high_target = make_agent("target", personality=high_target_personality)
    low_source = make_agent("source")
    low_target = make_agent("target", personality=low_target_personality)

    high_interest = run_positive_history(
        RomanticSystem(seed), high_source, high_target
    )
    low_interest = run_positive_history(
        RomanticSystem(seed), low_source, low_target
    )

    assert romantic_compatibility(seed, high_source, high_target) > 0.95
    assert romantic_compatibility(seed, low_source, low_target) < 0.55
    assert high_interest.attraction > low_interest.attraction + 5


def test_same_seed_and_completed_history_replay_identically() -> None:
    def replay() -> list[RomanticInterest]:
        source = make_agent("source")
        target = make_agent("target")
        system = RomanticSystem(2026)
        run_positive_history(system, source, target)
        return system.snapshots()

    assert replay() == replay()


def test_high_affinity_without_history_does_not_form_interest() -> None:
    first = make_agent("first")
    second = make_agent("second")
    relationship = SocialRelationship(
        agent_a="first",
        agent_b="second",
        affinity=80,
        interaction_count=1,
        first_interaction_at=100,
    )
    append_memory(first, second, "one", 20 * DAY, 3.0)
    append_memory(second, first, "one", 20 * DAY, 3.0)
    system = RomanticSystem(2026)

    system.record_conversation(
        first,
        second,
        relationship,
        interaction_id="one",
        world_minutes=20 * DAY,
        mood_component=0.0,
    )

    assert system.interest_between("first", "second").state == RomanticInterestState.NONE
    assert system.interest_between("second", "first").state == RomanticInterestState.NONE


def test_friendship_does_not_guarantee_romantic_interest() -> None:
    first = make_agent("first")
    second = make_agent("second")
    system = RomanticSystem(2026)
    relationship = SocialRelationship(
        agent_a="first",
        agent_b="second",
        affinity=12,
        interaction_count=10,
        state=RelationshipState.FRIEND,
        first_interaction_at=DAY,
    )
    for index in range(6):
        append_memory(first, second, f"negative-{index}", 20 * DAY + index, -2.0)
        append_memory(second, first, f"negative-{index}", 20 * DAY + index, -2.0)

    system.record_conversation(
        first,
        second,
        relationship,
        interaction_id="negative-6",
        world_minutes=21 * DAY,
        mood_component=-0.2,
    )

    assert system.interest_between("first", "second").state == RomanticInterestState.NONE


def test_rivalry_strongly_reduces_attraction_growth() -> None:
    neutral_first = make_agent("first")
    neutral_second = make_agent("second")
    rival_first = neutral_first.model_copy(deep=True)
    rival_second = neutral_second.model_copy(deep=True)

    neutral = run_positive_history(
        RomanticSystem(2026), neutral_first, neutral_second
    )
    rival = run_positive_history(
        RomanticSystem(2026),
        rival_first,
        rival_second,
        state=RelationshipState.RIVAL,
    )

    assert rival.attraction < neutral.attraction * 0.7
    assert rival.state == RomanticInterestState.NONE


def test_directional_interest_can_remain_unilateral() -> None:
    first = make_agent("first")
    second = make_agent("second")
    interests = [
        RomanticInterest(
            source_agent_id="first",
            target_agent_id="second",
            attraction=26.5,
            interaction_count=7,
            first_interaction_at=DAY,
        ),
        RomanticInterest(
            source_agent_id="second",
            target_agent_id="first",
            attraction=8,
            interaction_count=7,
            first_interaction_at=DAY,
        ),
    ]
    for index in range(6):
        append_memory(first, second, f"positive-{index}", 15 * DAY + index, 2.5)
        append_memory(second, first, f"positive-{index}", 15 * DAY + index, 2.5)
    relationship = SocialRelationship(
        agent_a="first",
        agent_b="second",
        affinity=30,
        interaction_count=8,
        first_interaction_at=DAY,
    )
    system = RomanticSystem(2026, interests=interests)

    outcome = system.record_conversation(
        first,
        second,
        relationship,
        interaction_id="forming",
        world_minutes=16 * DAY,
        mood_component=0.0,
    )

    assert outcome.mutual_transition is None
    assert system.interest_between("first", "second").state == RomanticInterestState.INTERESTED
    assert system.interest_between("second", "first").state == RomanticInterestState.NONE


def test_mutual_interest_forms_exactly_once_and_duplicate_is_ignored() -> None:
    first = make_agent("first")
    second = make_agent("second")
    interests = [
        RomanticInterest(
            source_agent_id=source,
            target_agent_id=target,
            attraction=26.5,
            interaction_count=7,
            first_interaction_at=DAY,
        )
        for source, target in (("first", "second"), ("second", "first"))
    ]
    for index in range(6):
        append_memory(first, second, f"positive-{index}", 15 * DAY + index, 2.5)
        append_memory(second, first, f"positive-{index}", 15 * DAY + index, 2.5)
    relationship = SocialRelationship(
        agent_a="first",
        agent_b="second",
        affinity=32,
        interaction_count=8,
        first_interaction_at=DAY,
    )
    system = RomanticSystem(2026, interests=interests)

    outcome = system.record_conversation(
        first,
        second,
        relationship,
        interaction_id="forming",
        world_minutes=16 * DAY,
        mood_component=0.0,
    )
    duplicate = system.record_conversation(
        first,
        second,
        relationship,
        interaction_id="forming",
        world_minutes=16 * DAY,
        mood_component=0.0,
    )

    assert len([update for update in outcome.directional_updates if update.transition]) == 2
    assert outcome.mutual_transition is not None
    assert outcome.mutual_transition.formed
    assert not duplicate.applied
    assert duplicate.mutual_transition is None


def test_interest_uses_hysteresis_and_can_end_after_sustained_negative_history() -> None:
    first = make_agent("first")
    second = make_agent("second")
    for index in range(6):
        append_memory(first, second, f"negative-{index}", 30 * DAY + index, -3.0)
        append_memory(second, first, f"negative-{index}", 30 * DAY + index, -3.0)
    system = RomanticSystem(
        2026,
        interests=[
            RomanticInterest(
                source_agent_id="first",
                target_agent_id="second",
                attraction=18,
                state=RomanticInterestState.INTERESTED,
                interaction_count=12,
                first_interaction_at=DAY,
                state_changed_at=10 * DAY,
            )
        ],
    )
    relationship = SocialRelationship(
        agent_a="first",
        agent_b="second",
        affinity=-20,
        interaction_count=13,
        state=RelationshipState.RIVAL,
        first_interaction_at=DAY,
    )

    outcome = system.record_conversation(
        first,
        second,
        relationship,
        interaction_id="ending",
        world_minutes=31 * DAY,
        mood_component=-0.3,
    )

    first_update = next(
        update for update in outcome.directional_updates
        if update.source_agent_id == "first"
    )
    assert first_update.transition is not None
    assert first_update.state_after == RomanticInterestState.NONE
    assert system.interest_between("first", "second").attraction < 18


def test_critical_need_prevents_social_seek_even_with_interest() -> None:
    initiator = make_agent("initiator", hunger=95)
    target = make_agent("target", x=110)
    system = SocialSystem(2026)

    opportunity = system.choose_partner(
        initiator,
        [initiator, target],
        world_minutes=12 * DAY,
        world_hour=12,
        interested_target_ids={target.id},
    )

    assert opportunity is None


def test_interest_biases_but_does_not_monopolize_hundreds_of_opportunities() -> None:
    initiator = make_agent("initiator")
    candidates = [make_agent(f"target-{index}", x=110) for index in range(5)]
    system = SocialSystem(2026)
    counts: Counter[str] = Counter()

    for index in range(400):
        opportunity = system.choose_partner(
            initiator,
            [initiator, *candidates],
            world_minutes=12 * 60 + index * 180,
            world_hour=12,
            interested_target_ids={"target-0"},
        )
        assert opportunity is not None
        counts[opportunity.target_agent_id] += 1

    assert counts["target-0"] > max(counts[target.id] for target in candidates[1:])
    assert counts["target-0"] < 280
    assert all(counts[target.id] > 0 for target in candidates)


def test_restart_preserves_romance_and_prevents_duplicate_transition_events(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'romance-restart.db').as_posix()}"
    repository = WorldRepository(database_url)
    agents = create_agents(2026, create_locations())[:2]
    first, second = agents
    interaction_id = "conversation-8"
    interests = [
        RomanticInterest(
            source_agent_id=source.id,
            target_agent_id=target.id,
            attraction=31,
            state=RomanticInterestState.INTERESTED,
            interaction_count=8,
            first_interaction_at=DAY,
            last_interaction_at=16 * DAY,
            last_evaluated_interaction_id=interaction_id,
            state_changed_at=16 * DAY,
            last_state_change_interaction_id=interaction_id,
            mutual_interest_started_at=16 * DAY,
            last_mutual_transition_interaction_id=interaction_id,
            last_compatibility=0.8,
            last_recent_consistency=1.0,
            last_attraction_delta=2.0,
        )
        for source, target in ((first, second), (second, first))
    ]
    event_factory = EventFactory()
    event = event_factory.create(
        EventType.MUTUAL_ROMANTIC_INTEREST_FORMED,
        world_time=WorldClock(16 * DAY).snapshot(),
        agent_ids=[first.id, second.id],
    )
    repository.save(
        seed=2026,
        total_minutes=16 * DAY,
        event_sequence=event.sequence,
        agents=agents,
        new_events=[event],
        romantic_interests=interests,
    )
    loaded = repository.load()
    repository.close()

    assert loaded is not None
    assert loaded.romantic_interests == interests
    resumed = RomanticSystem(2026, interests=loaded.romantic_interests)
    relationship = SocialRelationship(
        agent_a=min(first.id, second.id),
        agent_b=max(first.id, second.id),
        affinity=30,
        interaction_count=8,
        first_interaction_at=DAY,
    )
    duplicate = resumed.record_conversation(
        loaded.agents[0],
        loaded.agents[1],
        relationship,
        interaction_id=interaction_id,
        world_minutes=16 * DAY,
        mood_component=0.0,
    )

    assert not duplicate.applied
    assert len(loaded.events) == 1
