from dataclasses import dataclass
from enum import StrEnum

from ai_aquarium.domain import AgentState, EventType

MOOD_VERSION = 1
MOOD_MIN = -100.0
MOOD_MAX = 100.0


class MoodCause(StrEnum):
    CONVERSATION_POSITIVE = "CONVERSATION_POSITIVE"
    CONVERSATION_NEGATIVE = "CONVERSATION_NEGATIVE"
    FRIENDSHIP_FORMED = "FRIENDSHIP_FORMED"
    FRIENDSHIP_ENDED = "FRIENDSHIP_ENDED"
    RIVALRY_FORMED = "RIVALRY_FORMED"
    RIVALRY_ENDED = "RIVALRY_ENDED"
    HUNGER_HIGH = "HUNGER_HIGH"
    ENERGY_LOW = "ENERGY_LOW"
    MONEY_LOW = "MONEY_LOW"
    GOAL_COMPLETED = "GOAL_COMPLETED"
    GOAL_ABANDONED = "GOAL_ABANDONED"
    MUTUAL_ROMANTIC_INTEREST = "MUTUAL_ROMANTIC_INTEREST"
    ROMANTIC_RELATIONSHIP_STARTED = "ROMANTIC_RELATIONSHIP_STARTED"
    ROMANTIC_RELATIONSHIP_ENDED = "ROMANTIC_RELATIONSHIP_ENDED"


@dataclass(frozen=True)
class MoodParameters:
    half_life_minutes: float = 12 * 60.0
    event_minimum_change: float = 0.5
    conversation_affinity_threshold: float = 1.5
    conversation_positive: float = 3.0
    conversation_negative: float = -3.0
    friendship_formed: float = 10.0
    friendship_ended: float = -7.0
    rivalry_formed: float = -10.0
    rivalry_ended: float = 6.0
    hunger_high: float = -6.0
    energy_low: float = -5.0
    money_low: float = -4.0
    goal_completed: float = 4.0
    goal_abandoned: float = -2.0
    romantic_relationship_started: float = 6.0
    romantic_relationship_ended: float = -8.0


@dataclass(frozen=True)
class MoodChange:
    cause: MoodCause
    source_event_type: EventType
    previous_mood: float
    requested_delta: float
    applied_delta: float
    current_mood: float
    world_timestamp: float

    @property
    def is_significant(self) -> bool:
        return abs(self.applied_delta) >= 0.5


def advance_mood(
    agent: AgentState,
    world_minutes: float,
    parameters: MoodParameters | None = None,
) -> None:
    """Return mood toward baseline using simulated time only."""

    policy = parameters or MoodParameters()
    if world_minutes < agent.mood_updated_at:
        raise ValueError("world_minutes cannot precede mood_updated_at")
    if policy.half_life_minutes <= 0:
        raise ValueError("mood half-life must be positive")
    elapsed = world_minutes - agent.mood_updated_at
    if elapsed > 0 and agent.mood != agent.mood_baseline:
        retained = 0.5 ** (elapsed / policy.half_life_minutes)
        recovered = agent.mood_baseline + (agent.mood - agent.mood_baseline) * retained
        agent.mood = _clamp(recovered)
        if abs(agent.mood - agent.mood_baseline) < 1e-9:
            agent.mood = agent.mood_baseline
    agent.mood_updated_at = world_minutes
    agent.mood_version = MOOD_VERSION


def apply_mood_stimulus(
    agent: AgentState,
    *,
    delta: float,
    cause: MoodCause,
    source_event_type: EventType,
    world_minutes: float,
    parameters: MoodParameters | None = None,
) -> MoodChange:
    """Apply one explicit emotional stimulus after temporal recovery."""

    policy = parameters or MoodParameters()
    advance_mood(agent, world_minutes, policy)
    previous = agent.mood
    agent.mood = _clamp(previous + delta)
    applied = agent.mood - previous
    return MoodChange(
        cause=cause,
        source_event_type=source_event_type,
        previous_mood=round(previous, 6),
        requested_delta=delta,
        applied_delta=round(applied, 6),
        current_mood=round(agent.mood, 6),
        world_timestamp=world_minutes,
    )


def conversation_mood_stimulus(
    affinity_delta: float,
    parameters: MoodParameters | None = None,
) -> tuple[MoodCause, float] | None:
    policy = parameters or MoodParameters()
    if affinity_delta >= policy.conversation_affinity_threshold:
        return MoodCause.CONVERSATION_POSITIVE, policy.conversation_positive
    if affinity_delta <= -policy.conversation_affinity_threshold:
        return MoodCause.CONVERSATION_NEGATIVE, policy.conversation_negative
    return None


def stimulus_for_event(
    event_type: EventType,
    parameters: MoodParameters | None = None,
) -> tuple[MoodCause, float] | None:
    policy = parameters or MoodParameters()
    values = {
        EventType.FRIENDSHIP_FORMED: (
            MoodCause.FRIENDSHIP_FORMED,
            policy.friendship_formed,
        ),
        EventType.FRIENDSHIP_ENDED: (
            MoodCause.FRIENDSHIP_ENDED,
            policy.friendship_ended,
        ),
        EventType.RIVALRY_FORMED: (MoodCause.RIVALRY_FORMED, policy.rivalry_formed),
        EventType.RIVALRY_ENDED: (MoodCause.RIVALRY_ENDED, policy.rivalry_ended),
        EventType.HUNGER_HIGH: (MoodCause.HUNGER_HIGH, policy.hunger_high),
        EventType.ENERGY_LOW: (MoodCause.ENERGY_LOW, policy.energy_low),
        EventType.MONEY_LOW: (MoodCause.MONEY_LOW, policy.money_low),
        EventType.GOAL_COMPLETED: (
            MoodCause.GOAL_COMPLETED,
            policy.goal_completed,
        ),
        EventType.GOAL_ABANDONED: (
            MoodCause.GOAL_ABANDONED,
            policy.goal_abandoned,
        ),
        EventType.ROMANTIC_RELATIONSHIP_STARTED: (
            MoodCause.ROMANTIC_RELATIONSHIP_STARTED,
            policy.romantic_relationship_started,
        ),
        EventType.ROMANTIC_RELATIONSHIP_ENDED: (
            MoodCause.ROMANTIC_RELATIONSHIP_ENDED,
            policy.romantic_relationship_ended,
        ),
    }
    return values.get(event_type)


def _clamp(value: float) -> float:
    return max(MOOD_MIN, min(MOOD_MAX, value))
