from collections.abc import Callable

import pytest

from ai_aquarium.clock import WorldClock
from ai_aquarium.domain import EventScoringState, EventType, StoryCategory, WorldEvent
from ai_aquarium.event_scoring import EventScoringParameters, EventScoringSystem
from ai_aquarium.events import EventFactory

EventBuilder = Callable[
    [EventType, float, list[str], dict[str, str | int | float | bool | None] | None],
    WorldEvent,
]


@pytest.fixture
def event_builder() -> EventBuilder:
    factory = EventFactory()

    def build(
        event_type: EventType,
        minute: float,
        participants: list[str],
        metadata: dict[str, str | int | float | bool | None] | None = None,
    ) -> WorldEvent:
        return factory.create(
            event_type,
            WorldClock(minute).snapshot(),
            agent_ids=participants,
            metadata=metadata,
        )

    return build


@pytest.fixture
def known_story_events(event_builder: EventBuilder) -> list[WorldEvent]:
    pair = ["agent-08", "agent-04"]
    return [
        event_builder(EventType.SALARY_RECEIVED, 1_000, ["agent-08"], {"salary_cents": 1_300}),
        event_builder(
            EventType.ROMANTIC_INTEREST_FORMED,
            2_000,
            pair,
            {"attraction_after": 31.0},
        ),
        event_builder(EventType.MUTUAL_ROMANTIC_INTEREST_FORMED, 3_000, pair),
        event_builder(
            EventType.ROMANTIC_RELATIONSHIP_STARTED,
            4_000,
            pair,
            {"stability_after": 68.0, "evidence_observations": 8},
        ),
    ]


def test_relationship_start_scores_clearly_above_salary(event_builder: EventBuilder) -> None:
    scorer = EventScoringSystem()
    salary = scorer.score(
        event_builder(
            EventType.SALARY_RECEIVED,
            100,
            ["agent-01"],
            {"salary_cents": 1_500},
        )
    )
    relationship = scorer.score(
        event_builder(
            EventType.ROMANTIC_RELATIONSHIP_STARTED,
            200,
            ["agent-01", "agent-02"],
            {"stability_after": 68.0, "evidence_observations": 8},
        )
    )

    assert relationship.score >= salary.score + 50
    assert relationship.components.base > salary.components.base
    assert salary.score < 25
    assert relationship.score == min(
        100,
        round(
            relationship.components.base
            + relationship.components.rarity
            + relationship.components.repetition
            + relationship.components.magnitude
            + relationship.components.continuity,
            2,
        ),
    )


def test_semantic_repetition_reduces_score(event_builder: EventBuilder) -> None:
    scorer = EventScoringSystem()
    first = scorer.score(
        event_builder(
            EventType.FINANCIAL_RESERVE_LOW,
            100,
            ["agent-03"],
            {"reserve_days": 7.0, "threshold_days": 14.0},
        )
    )
    repeated = scorer.score(
        event_builder(
            EventType.FINANCIAL_RESERVE_LOW,
            130,
            ["agent-03"],
            {"reserve_days": 7.0, "threshold_days": 14.0},
        )
    )

    assert repeated.components.repetition < 0
    assert repeated.score < first.score
    assert repeated.semantic_key == first.semantic_key


def test_rarity_is_bounded_for_routine_events_and_decays(
    event_builder: EventBuilder,
) -> None:
    scorer = EventScoringSystem()
    first = scorer.score(
        event_builder(EventType.DESTINATION_CHOSEN, 100, ["agent-01"])
    )
    second = scorer.score(
        event_builder(EventType.DESTINATION_CHOSEN, 200, ["agent-02"])
    )

    assert first.components.rarity == 3
    assert first.score == 7
    assert 0 < second.components.rarity < first.components.rarity


def test_repetition_penalty_fades_after_long_interval(event_builder: EventBuilder) -> None:
    scorer = EventScoringSystem()
    scorer.score(
        event_builder(EventType.MONEY_LOW, 100, ["agent-04"], {"money_after_cents": 200})
    )
    short_gap = scorer.score(
        event_builder(EventType.MONEY_LOW, 160, ["agent-04"], {"money_after_cents": 200})
    )
    long_gap = scorer.score(
        event_builder(
            EventType.MONEY_LOW,
            160 + 3 * 24 * 60,
            ["agent-04"],
            {"money_after_cents": 200},
        )
    )

    assert short_gap.components.repetition < 0
    assert long_gap.components.repetition == 0
    assert long_gap.score > short_gap.score


def test_romantic_history_adds_continuity(event_builder: EventBuilder) -> None:
    isolated = EventScoringSystem().score(
        event_builder(
            EventType.ROMANTIC_RELATIONSHIP_STARTED,
            3_000,
            ["agent-01", "agent-02"],
            {"stability_after": 65.0, "evidence_observations": 8},
        )
    )

    chained_scorer = EventScoringSystem()
    chained_scorer.score(
        event_builder(
            EventType.ROMANTIC_INTEREST_FORMED,
            1_000,
            ["agent-01", "agent-02"],
            {"attraction_after": 30.0},
        )
    )
    chained_scorer.score(
        event_builder(
            EventType.MUTUAL_ROMANTIC_INTEREST_FORMED,
            2_000,
            ["agent-02", "agent-01"],
        )
    )
    chained = chained_scorer.score(
        event_builder(
            EventType.ROMANTIC_RELATIONSHIP_STARTED,
            3_000,
            ["agent-01", "agent-02"],
            {"stability_after": 65.0, "evidence_observations": 8},
        )
    )

    assert isolated.components.continuity == 0
    assert chained.components.continuity > 0
    assert chained.score > isolated.score
    assert chained.story_thread_id == "romance:agent-01:agent-02"


def test_financial_magnitude_distinguishes_mild_and_severe_pressure(
    event_builder: EventBuilder,
) -> None:
    mild = EventScoringSystem().score(
        event_builder(
            EventType.FINANCIAL_RESERVE_LOW,
            100,
            ["agent-05"],
            {"reserve_days": 13.5, "threshold_days": 14.0},
        )
    )
    severe = EventScoringSystem().score(
        event_builder(
            EventType.FINANCIAL_RESERVE_LOW,
            100,
            ["agent-05"],
            {"reserve_days": 0.5, "threshold_days": 14.0},
        )
    )

    assert severe.components.magnitude > mild.components.magnitude + 8
    assert severe.score > mild.score + 8


def test_financial_magnitude_uses_bounded_recent_pressure_context(
    event_builder: EventBuilder,
) -> None:
    isolated = EventScoringSystem().score(
        event_builder(
            EventType.RECURRING_EXPENSE_MISSED,
            3_000,
            ["agent-06"],
            {"total_cost_cents": 800, "money_before_cents": 700},
        )
    )
    trajectory = EventScoringSystem()
    trajectory.score(
        event_builder(EventType.MONEY_LOW, 1_000, ["agent-06"], {"money_after_cents": 700})
    )
    trajectory.score(
        event_builder(
            EventType.FINANCIAL_RESERVE_LOW,
            2_000,
            ["agent-06"],
            {"reserve_days": 4.0, "threshold_days": 14.0},
        )
    )
    contextual = trajectory.score(
        event_builder(
            EventType.RECURRING_EXPENSE_MISSED,
            3_000,
            ["agent-06"],
            {"total_cost_cents": 800, "money_before_cents": 700},
        )
    )

    assert contextual.components.magnitude == isolated.components.magnitude + 4
    assert contextual.components.continuity > 0


def test_restart_preserves_story_continuity(event_builder: EventBuilder) -> None:
    pair = ["agent-07", "agent-02"]
    first = event_builder(
        EventType.ROMANTIC_INTEREST_FORMED,
        1_000,
        pair,
        {"attraction_after": 30.0},
    )
    mutual = event_builder(EventType.MUTUAL_ROMANTIC_INTEREST_FORMED, 2_000, pair)
    started = event_builder(
        EventType.ROMANTIC_RELATIONSHIP_STARTED,
        3_000,
        pair,
        {"stability_after": 70.0, "evidence_observations": 8},
    )

    uninterrupted = EventScoringSystem()
    uninterrupted.score(first)
    uninterrupted.score(mutual)
    expected = uninterrupted.score(started)

    before_restart = EventScoringSystem()
    before_restart.score(first)
    before_restart.score(mutual)
    restored = EventScoringSystem(
        EventScoringState.model_validate_json(before_restart.state().model_dump_json())
    )
    actual = restored.score(started)

    assert actual == expected
    assert actual.components.continuity > 0
    assert restored.thread_snapshots()[0].event_count == 3


def test_known_replay_is_deterministic(known_story_events: list[WorldEvent]) -> None:
    first = EventScoringSystem().replay(known_story_events)
    second = EventScoringSystem().replay(known_story_events)

    assert first == second
    assert [item.story_thread_id for item in first] == [
        None,
        "romance:agent-04:agent-08",
        "romance:agent-04:agent-08",
        "romance:agent-04:agent-08",
    ]


def test_threads_are_canonical_bounded_and_expire(event_builder: EventBuilder) -> None:
    parameters = EventScoringParameters(thread_limit=2, thread_expiry_minutes=100)
    scorer = EventScoringSystem(parameters=parameters)
    scorer.score(event_builder(EventType.FRIENDSHIP_FORMED, 0, ["agent-02", "agent-01"]))
    scorer.score(event_builder(EventType.HUNGER_HIGH, 10, ["agent-03"]))
    scorer.score(event_builder(EventType.MONEY_LOW, 20, ["agent-04"]))
    scorer.score(event_builder(EventType.AGENT_MOVED, 200, ["agent-05"]))

    state = scorer.state()
    assert len(state.story_threads) == 2
    assert state.expired_thread_count == 2
    assert all(not thread.active for thread in state.story_threads)
    assert all(thread.category != StoryCategory.ROUTINE for thread in state.story_threads)


def test_scoring_is_idempotent_for_recent_event(event_builder: EventBuilder) -> None:
    scorer = EventScoringSystem()
    event = event_builder(EventType.GOAL_STARTED, 100, ["agent-01"])

    assert scorer.score(event) == scorer.score(event)
    assert scorer.state().event_type_counts == {EventType.GOAL_STARTED.value: 1}


def test_scoring_does_not_mutate_structured_event(event_builder: EventBuilder) -> None:
    event = event_builder(
        EventType.HOME_CHANGED,
        500,
        ["agent-01"],
        {
            "direction": "DOWNGRADE",
            "previous_housing_cost_cents": 700,
            "expected_expense_change_cents": -100,
            "reserve_after_days": 30.0,
        },
    )
    before = event.model_copy(deep=True)

    EventScoringSystem().score(event)

    assert event == before
