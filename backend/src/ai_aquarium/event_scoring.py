from __future__ import annotations

import math
from collections import Counter, deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from ai_aquarium.domain import (
    EventScoreComponents,
    EventScoringState,
    EventType,
    ScoredEvent,
    StoryCategory,
    StoryThread,
    WorldEvent,
)

BASE_SCORES: Mapping[EventType, float] = {
    EventType.WORLD_STARTED: 25,
    EventType.WORLD_RESUMED: 12,
    EventType.DESTINATION_CHOSEN: 4,
    EventType.AGENT_MOVED: 3,
    EventType.HUNGER_HIGH: 38,
    EventType.ENERGY_LOW: 38,
    EventType.FOOD_PURCHASE_STARTED: 5,
    EventType.FOOD_PURCHASED: 10,
    EventType.FOOD_PURCHASE_FAILED: 42,
    EventType.FOOD_CONSUMED: 8,
    EventType.MONEY_LOW: 42,
    EventType.FOOD_LOW: 30,
    EventType.WORK_COMMUTE_STARTED: 5,
    EventType.WORK_STARTED: 8,
    EventType.WORK_FINISHED: 10,
    EventType.SALARY_RECEIVED: 14,
    EventType.EATING_STARTED: 5,
    EventType.AGENT_ATE: 9,
    EventType.EATING_FINISHED: 6,
    EventType.REST_STARTED: 5,
    EventType.REST_FINISHED: 7,
    EventType.SLEEP_STARTED: 5,
    EventType.SLEEP_FINISHED: 8,
    EventType.SOCIAL_APPROACH_STARTED: 8,
    EventType.CONVERSATION_STARTED: 10,
    EventType.CONVERSATION_FINISHED: 20,
    EventType.AFFINITY_CHANGED: 25,
    EventType.FRIENDSHIP_FORMED: 62,
    EventType.FRIENDSHIP_ENDED: 58,
    EventType.RIVALRY_FORMED: 66,
    EventType.RIVALRY_ENDED: 58,
    EventType.MOOD_CHANGED: 22,
    EventType.GOAL_STARTED: 35,
    EventType.GOAL_COMPLETED: 62,
    EventType.GOAL_ABANDONED: 50,
    EventType.RECURRING_EXPENSE_PAID: 18,
    EventType.RECURRING_EXPENSE_MISSED: 52,
    EventType.FINANCIAL_RESERVE_LOW: 48,
    EventType.HOME_CHANGED: 62,
    EventType.ROMANTIC_INTEREST_FORMED: 58,
    EventType.ROMANTIC_INTEREST_ENDED: 52,
    EventType.MUTUAL_ROMANTIC_INTEREST_FORMED: 70,
    EventType.MUTUAL_ROMANTIC_INTEREST_ENDED: 62,
    EventType.ROMANTIC_RELATIONSHIP_STARTED: 80,
    EventType.ROMANTIC_RELATIONSHIP_ENDED: 84,
}


EVENT_CATEGORIES: Mapping[EventType, StoryCategory] = {
    EventType.WORLD_STARTED: StoryCategory.WORLD,
    EventType.WORLD_RESUMED: StoryCategory.WORLD,
    EventType.DESTINATION_CHOSEN: StoryCategory.ROUTINE,
    EventType.AGENT_MOVED: StoryCategory.ROUTINE,
    EventType.HUNGER_HIGH: StoryCategory.SURVIVAL,
    EventType.ENERGY_LOW: StoryCategory.SURVIVAL,
    EventType.FOOD_PURCHASE_STARTED: StoryCategory.ROUTINE,
    EventType.FOOD_PURCHASED: StoryCategory.ROUTINE,
    EventType.FOOD_PURCHASE_FAILED: StoryCategory.SURVIVAL,
    EventType.FOOD_CONSUMED: StoryCategory.ROUTINE,
    EventType.MONEY_LOW: StoryCategory.ECONOMY,
    EventType.FOOD_LOW: StoryCategory.SURVIVAL,
    EventType.WORK_COMMUTE_STARTED: StoryCategory.ROUTINE,
    EventType.WORK_STARTED: StoryCategory.ROUTINE,
    EventType.WORK_FINISHED: StoryCategory.ROUTINE,
    EventType.SALARY_RECEIVED: StoryCategory.ECONOMY,
    EventType.EATING_STARTED: StoryCategory.ROUTINE,
    EventType.AGENT_ATE: StoryCategory.ROUTINE,
    EventType.EATING_FINISHED: StoryCategory.ROUTINE,
    EventType.REST_STARTED: StoryCategory.ROUTINE,
    EventType.REST_FINISHED: StoryCategory.ROUTINE,
    EventType.SLEEP_STARTED: StoryCategory.ROUTINE,
    EventType.SLEEP_FINISHED: StoryCategory.ROUTINE,
    EventType.SOCIAL_APPROACH_STARTED: StoryCategory.SOCIAL,
    EventType.CONVERSATION_STARTED: StoryCategory.SOCIAL,
    EventType.CONVERSATION_FINISHED: StoryCategory.SOCIAL,
    EventType.AFFINITY_CHANGED: StoryCategory.SOCIAL,
    EventType.FRIENDSHIP_FORMED: StoryCategory.SOCIAL,
    EventType.FRIENDSHIP_ENDED: StoryCategory.SOCIAL,
    EventType.RIVALRY_FORMED: StoryCategory.SOCIAL,
    EventType.RIVALRY_ENDED: StoryCategory.SOCIAL,
    EventType.MOOD_CHANGED: StoryCategory.ROUTINE,
    EventType.GOAL_STARTED: StoryCategory.PERSONAL_GOAL,
    EventType.GOAL_COMPLETED: StoryCategory.PERSONAL_GOAL,
    EventType.GOAL_ABANDONED: StoryCategory.PERSONAL_GOAL,
    EventType.RECURRING_EXPENSE_PAID: StoryCategory.ECONOMY,
    EventType.RECURRING_EXPENSE_MISSED: StoryCategory.ECONOMY,
    EventType.FINANCIAL_RESERVE_LOW: StoryCategory.ECONOMY,
    EventType.HOME_CHANGED: StoryCategory.HOUSING,
    EventType.ROMANTIC_INTEREST_FORMED: StoryCategory.ROMANCE,
    EventType.ROMANTIC_INTEREST_ENDED: StoryCategory.ROMANCE,
    EventType.MUTUAL_ROMANTIC_INTEREST_FORMED: StoryCategory.ROMANCE,
    EventType.MUTUAL_ROMANTIC_INTEREST_ENDED: StoryCategory.ROMANCE,
    EventType.ROMANTIC_RELATIONSHIP_STARTED: StoryCategory.ROMANCE,
    EventType.ROMANTIC_RELATIONSHIP_ENDED: StoryCategory.ROMANCE,
}


THREAD_EVENT_TYPES = frozenset(
    {
        EventType.HUNGER_HIGH,
        EventType.ENERGY_LOW,
        EventType.FOOD_PURCHASE_FAILED,
        EventType.FOOD_LOW,
        EventType.MONEY_LOW,
        EventType.FRIENDSHIP_FORMED,
        EventType.FRIENDSHIP_ENDED,
        EventType.RIVALRY_FORMED,
        EventType.RIVALRY_ENDED,
        EventType.GOAL_STARTED,
        EventType.GOAL_COMPLETED,
        EventType.GOAL_ABANDONED,
        EventType.RECURRING_EXPENSE_MISSED,
        EventType.FINANCIAL_RESERVE_LOW,
        EventType.HOME_CHANGED,
        EventType.ROMANTIC_INTEREST_FORMED,
        EventType.ROMANTIC_INTEREST_ENDED,
        EventType.MUTUAL_ROMANTIC_INTEREST_FORMED,
        EventType.MUTUAL_ROMANTIC_INTEREST_ENDED,
        EventType.ROMANTIC_RELATIONSHIP_STARTED,
        EventType.ROMANTIC_RELATIONSHIP_ENDED,
    }
)


CONTINUITY_PREDECESSORS: Mapping[EventType, frozenset[EventType]] = {
    EventType.FRIENDSHIP_FORMED: frozenset({EventType.AFFINITY_CHANGED}),
    EventType.FRIENDSHIP_ENDED: frozenset(
        {EventType.FRIENDSHIP_FORMED, EventType.AFFINITY_CHANGED}
    ),
    EventType.RIVALRY_FORMED: frozenset({EventType.AFFINITY_CHANGED}),
    EventType.RIVALRY_ENDED: frozenset(
        {EventType.RIVALRY_FORMED, EventType.AFFINITY_CHANGED}
    ),
    EventType.GOAL_COMPLETED: frozenset({EventType.GOAL_STARTED}),
    EventType.GOAL_ABANDONED: frozenset({EventType.GOAL_STARTED}),
    EventType.RECURRING_EXPENSE_MISSED: frozenset(
        {EventType.MONEY_LOW, EventType.FINANCIAL_RESERVE_LOW}
    ),
    EventType.FINANCIAL_RESERVE_LOW: frozenset(
        {EventType.MONEY_LOW, EventType.RECURRING_EXPENSE_MISSED}
    ),
    EventType.HOME_CHANGED: frozenset(
        {EventType.MONEY_LOW, EventType.RECURRING_EXPENSE_MISSED, EventType.FINANCIAL_RESERVE_LOW}
    ),
    EventType.MUTUAL_ROMANTIC_INTEREST_FORMED: frozenset(
        {EventType.ROMANTIC_INTEREST_FORMED}
    ),
    EventType.MUTUAL_ROMANTIC_INTEREST_ENDED: frozenset(
        {EventType.ROMANTIC_INTEREST_ENDED, EventType.MUTUAL_ROMANTIC_INTEREST_FORMED}
    ),
    EventType.ROMANTIC_RELATIONSHIP_STARTED: frozenset(
        {
            EventType.ROMANTIC_INTEREST_FORMED,
            EventType.MUTUAL_ROMANTIC_INTEREST_FORMED,
        }
    ),
    EventType.ROMANTIC_RELATIONSHIP_ENDED: frozenset(
        {
            EventType.ROMANTIC_INTEREST_ENDED,
            EventType.MUTUAL_ROMANTIC_INTEREST_ENDED,
            EventType.ROMANTIC_RELATIONSHIP_STARTED,
        }
    ),
}


DIRECTIONAL_EVENT_TYPES = frozenset(
    {EventType.ROMANTIC_INTEREST_FORMED, EventType.ROMANTIC_INTEREST_ENDED}
)


@dataclass(frozen=True)
class EventScoringParameters:
    base_scores: Mapping[EventType, float] = field(default_factory=lambda: BASE_SCORES)
    history_limit: int = 128
    thread_limit: int = 128
    repetition_window_minutes: float = 3 * 24 * 60
    continuity_window_minutes: float = 60 * 24 * 60
    thread_expiry_minutes: float = 60 * 24 * 60
    repetition_max_penalty: float = 16.0
    continuity_max_bonus: float = 10.0
    notable_rarity_max_bonus: float = 8.0
    routine_rarity_max_bonus: float = 3.0
    routine_base_ceiling: float = 24.0
    economic_reference_cents: float = 2_000.0

    def __post_init__(self) -> None:
        if set(self.base_scores) != set(EventType):
            raise ValueError("base score table must cover every EventType")
        if set(EVENT_CATEGORIES) != set(EventType):
            raise ValueError("category table must cover every EventType")
        if self.history_limit < 1 or self.thread_limit < 1:
            raise ValueError("event scoring history limits must be positive")


class EventScoringSystem:
    """Deterministic, read-only observer over already-produced world events."""

    def __init__(
        self,
        state: EventScoringState | None = None,
        parameters: EventScoringParameters | None = None,
    ) -> None:
        self.parameters = parameters or EventScoringParameters()
        restored = state or EventScoringState()
        self._type_counts: Counter[str] = Counter(restored.event_type_counts)
        self._recent: deque[ScoredEvent] = deque(
            restored.recent_scored_events[-self.parameters.history_limit :],
            maxlen=self.parameters.history_limit,
        )
        self._threads = {
            thread.id: thread
            for thread in restored.story_threads[-self.parameters.thread_limit :]
        }
        self._expired_thread_count = restored.expired_thread_count
        self._last_scored_sequence = restored.last_scored_sequence

    def score(self, event: WorldEvent) -> ScoredEvent:
        if event.sequence <= self._last_scored_sequence:
            existing = next(
                (item for item in self._recent if item.event_id == event.id), None
            )
            if existing is not None:
                return existing
            raise ValueError("event sequence must advance monotonically")

        now = event.world_time.total_minutes
        self._expire_threads(now)
        category = EVENT_CATEGORIES[event.type]
        base = float(self.parameters.base_scores[event.type])
        rarity = self._rarity_bonus(event.type, base)
        semantic_key = self._semantic_key(event)
        repetition = self._repetition_penalty(semantic_key, now)
        magnitude = self._magnitude_bonus(event)
        continuity = self._continuity_bonus(event, now)
        thread_id = self._thread_id(event, category)
        components = EventScoreComponents(
            base=base,
            rarity=_round_component(rarity),
            repetition=_round_component(repetition),
            magnitude=_round_component(magnitude),
            continuity=_round_component(continuity),
        )
        final = _round_score(
            components.base
            + components.rarity
            + components.repetition
            + components.magnitude
            + components.continuity
        )
        scored = ScoredEvent(
            event_id=event.id,
            event_sequence=event.sequence,
            event_type=event.type,
            category=category,
            participant_ids=list(event.agent_ids),
            world_timestamp=now,
            score=final,
            components=components,
            semantic_key=semantic_key,
            story_thread_id=thread_id,
        )
        self._recent.append(scored)
        self._type_counts[event.type.value] += 1
        self._last_scored_sequence = event.sequence
        if thread_id is not None:
            self._record_thread(scored, thread_id)
        self._prune_threads()
        return scored

    def replay(self, events: Iterable[WorldEvent]) -> list[ScoredEvent]:
        return [self.score(event) for event in events]

    def recent_snapshots(self) -> list[ScoredEvent]:
        return list(reversed(self._recent))

    def thread_snapshots(self) -> list[StoryThread]:
        return sorted(
            self._threads.values(),
            key=lambda thread: (not thread.active, -thread.last_event_at, thread.id),
        )

    def state(self) -> EventScoringState:
        return EventScoringState(
            last_scored_sequence=self._last_scored_sequence,
            event_type_counts=dict(sorted(self._type_counts.items())),
            recent_scored_events=list(self._recent),
            story_threads=sorted(self._threads.values(), key=lambda item: item.id),
            expired_thread_count=self._expired_thread_count,
        )

    def _rarity_bonus(self, event_type: EventType, base: float) -> float:
        prior_count = self._type_counts[event_type.value]
        cap = (
            self.parameters.routine_rarity_max_bonus
            if base <= self.parameters.routine_base_ceiling
            else self.parameters.notable_rarity_max_bonus
        )
        return cap / math.sqrt(prior_count + 1)

    def _repetition_penalty(self, semantic_key: str, now: float) -> float:
        previous = next(
            (item for item in reversed(self._recent) if item.semantic_key == semantic_key),
            None,
        )
        if previous is None:
            return 0.0
        elapsed = max(0.0, now - previous.world_timestamp)
        window = self.parameters.repetition_window_minutes
        if elapsed >= window:
            return 0.0
        return -self.parameters.repetition_max_penalty * (1.0 - elapsed / window)

    def _continuity_bonus(self, event: WorldEvent, now: float) -> float:
        predecessors = CONTINUITY_PREDECESSORS.get(event.type)
        if (
            event.type == EventType.HOME_CHANGED
            and event.metadata.get("direction") != "DOWNGRADE"
        ):
            predecessors = None
        if not predecessors:
            return 0.0
        participants = tuple(sorted(event.agent_ids))
        recent_times = (
            item.world_timestamp
            for item in self._recent
            if item.event_type in predecessors
            and tuple(sorted(item.participant_ids)) == participants
            and 0 <= now - item.world_timestamp
            <= self.parameters.continuity_window_minutes
        )
        thread_times = (
            thread.last_event_at
            for thread in self._threads.values()
            if thread.active
            and thread.last_event_type in predecessors
            and tuple(thread.participant_ids) == participants
            and 0 <= now - thread.last_event_at
            <= self.parameters.continuity_window_minutes
        )
        previous_time = max((*recent_times, *thread_times), default=None)
        if previous_time is None:
            return 0.0
        elapsed = now - previous_time
        freshness = 1.0 - 0.5 * elapsed / self.parameters.continuity_window_minutes
        return self.parameters.continuity_max_bonus * max(0.5, freshness)

    def _magnitude_bonus(self, event: WorldEvent) -> float:
        metadata = event.metadata
        if event.type == EventType.FINANCIAL_RESERVE_LOW:
            reserve = _number(metadata, "reserve_days")
            threshold = max(1.0, _number(metadata, "threshold_days", 14.0))
            deficit = 1.0 - _clamp(reserve / threshold, 0.0, 1.0)
            context = min(4.0, 2.0 * self._recent_financial_pressure_count(event))
            return 2.0 + 10.0 * deficit + context
        if event.type == EventType.RECURRING_EXPENSE_MISSED:
            cost = max(1.0, _number(metadata, "total_cost_cents", 1.0))
            money = _number(metadata, "money_before_cents")
            pressure = 1.0 - _clamp(money / (cost * 2.0), 0.0, 1.0)
            context = min(4.0, 2.0 * self._recent_financial_pressure_count(event))
            return 4.0 + 8.0 * pressure + context
        if event.type in {EventType.MONEY_LOW, EventType.FOOD_PURCHASE_FAILED}:
            money = _number(
                metadata,
                "money_after_cents",
                _number(metadata, "money_before_cents"),
            )
            pressure = 1.0 - _clamp(
                money / self.parameters.economic_reference_cents, 0.0, 1.0
            )
            return 2.0 + 8.0 * pressure
        if event.type == EventType.HUNGER_HIGH:
            current = _number(metadata, "current_value", 75.0)
            return 2.0 + 8.0 * _clamp((current - 75.0) / 25.0, 0.0, 1.0)
        if event.type == EventType.ENERGY_LOW:
            current = _number(metadata, "current_value", 25.0)
            return 2.0 + 8.0 * _clamp((25.0 - current) / 25.0, 0.0, 1.0)
        if event.type == EventType.AFFINITY_CHANGED:
            return min(8.0, abs(_number(metadata, "affinity_delta")) * 2.0)
        if event.type in {
            EventType.FRIENDSHIP_FORMED,
            EventType.FRIENDSHIP_ENDED,
            EventType.RIVALRY_FORMED,
            EventType.RIVALRY_ENDED,
        }:
            return min(6.0, abs(_number(metadata, "affinity")) / 5.0)
        if event.type == EventType.HOME_CHANGED:
            previous_cost = max(
                1.0, _number(metadata, "previous_housing_cost_cents", 1.0)
            )
            expense_change = abs(_number(metadata, "expected_expense_change_cents"))
            reserve_after = _number(metadata, "reserve_after_days", 90.0)
            cost_scale = _clamp(expense_change / previous_cost, 0.0, 1.0)
            reserve_pressure = 1.0 - _clamp(reserve_after / 90.0, 0.0, 1.0)
            return 3.0 + 4.0 * cost_scale + 3.0 * reserve_pressure
        if event.type in DIRECTIONAL_EVENT_TYPES:
            attraction = _number(
                metadata,
                "attraction_after",
                _number(metadata, "attraction_before"),
            )
            return 2.0 + 4.0 * _clamp(attraction / 100.0, 0.0, 1.0)
        if event.type in {
            EventType.ROMANTIC_RELATIONSHIP_STARTED,
            EventType.ROMANTIC_RELATIONSHIP_ENDED,
        }:
            stability = _number(
                metadata,
                "stability_after",
                _number(metadata, "stability_before", 50.0),
            )
            evidence = _number(metadata, "evidence_observations")
            return 3.0 + 3.0 * _clamp(stability / 100.0, 0.0, 1.0) + min(
                2.0, evidence / 4.0
            )
        if event.type == EventType.SALARY_RECEIVED:
            salary = _number(metadata, "salary_cents")
            return min(2.0, salary / 1_000.0)
        if event.type == EventType.GOAL_COMPLETED:
            duration = _number(metadata, "duration_minutes")
            return min(4.0, duration / (7 * 24 * 60))
        return 0.0

    def _recent_financial_pressure_count(self, event: WorldEvent) -> int:
        now = event.world_time.total_minutes
        participants = tuple(sorted(event.agent_ids))
        pressure_types = {
            EventType.MONEY_LOW,
            EventType.FOOD_PURCHASE_FAILED,
            EventType.RECURRING_EXPENSE_MISSED,
            EventType.FINANCIAL_RESERVE_LOW,
        }
        return sum(
            1
            for item in self._recent
            if item.event_type in pressure_types
            and tuple(sorted(item.participant_ids)) == participants
            and 0 <= now - item.world_timestamp <= self.parameters.continuity_window_minutes
        )

    def _semantic_key(self, event: WorldEvent) -> str:
        participants = (
            tuple(event.agent_ids)
            if event.type in DIRECTIONAL_EVENT_TYPES
            else tuple(sorted(event.agent_ids))
        )
        suffix = ":".join(participants) if participants else "world"
        return f"{event.type.value}:{suffix}"

    @staticmethod
    def _thread_id(event: WorldEvent, category: StoryCategory) -> str | None:
        if event.type not in THREAD_EVENT_TYPES or not event.agent_ids:
            return None
        participants = ":".join(sorted(event.agent_ids))
        prefix = "goal" if category == StoryCategory.PERSONAL_GOAL else category.value
        return f"{prefix}:{participants}"

    def _record_thread(self, event: ScoredEvent, thread_id: str) -> None:
        now = event.world_timestamp
        current = self._threads.get(thread_id)
        if current is None or not current.active:
            self._threads[thread_id] = StoryThread(
                id=thread_id,
                category=event.category,
                participant_ids=sorted(event.participant_ids),
                started_at=now,
                last_event_at=now,
                event_count=1,
                cumulative_score=event.score,
                peak_score=event.score,
                last_event_type=event.event_type,
            )
            return
        self._threads[thread_id] = current.model_copy(
            update={
                "last_event_at": now,
                "event_count": current.event_count + 1,
                "cumulative_score": round(current.cumulative_score + event.score, 2),
                "peak_score": max(current.peak_score, event.score),
                "last_event_type": event.event_type,
            }
        )

    def _expire_threads(self, now: float) -> None:
        for thread_id, thread in list(self._threads.items()):
            if (
                thread.active
                and now - thread.last_event_at >= self.parameters.thread_expiry_minutes
            ):
                self._threads[thread_id] = thread.model_copy(update={"active": False})
                self._expired_thread_count += 1

    def _prune_threads(self) -> None:
        excess = len(self._threads) - self.parameters.thread_limit
        if excess <= 0:
            return
        oldest_first = sorted(
            self._threads.values(),
            key=lambda thread: (thread.active, thread.last_event_at, thread.id),
        )
        for thread in oldest_first[:excess]:
            del self._threads[thread.id]


def _number(
    metadata: Mapping[str, str | int | float | bool | None],
    key: str,
    default: float = 0.0,
) -> float:
    value = metadata.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value)


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _round_component(value: float) -> float:
    return round(value, 2)


def _round_score(value: float) -> float:
    return round(_clamp(value, 0.0, 100.0), 2)
