from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator


class LocationKind(StrEnum):
    HOME = "HOME"
    WORKPLACE = "WORKPLACE"
    MARKET = "MARKET"
    BANK = "BANK"
    PARK = "PARK"
    CAFE = "CAFE"
    OFFICE = "OFFICE"
    WORKSHOP = "WORKSHOP"


class LocationCategory(StrEnum):
    RESIDENCE = "RESIDENCE"
    COMMERCE = "COMMERCE"
    OFFICE = "OFFICE"
    WORKSHOP = "WORKSHOP"
    SOCIAL = "SOCIAL"
    SERVICE = "SERVICE"


class LocationFunction(StrEnum):
    RESIDENCE = "RESIDENCE"
    WORKPLACE = "WORKPLACE"
    FOOD_RETAIL = "FOOD_RETAIL"
    SOCIAL = "SOCIAL"
    SERVICE = "SERVICE"


class ActionType(StrEnum):
    WANDER = "WANDER"
    WORK = "WORK"
    BUY_FOOD = "BUY_FOOD"
    EAT = "EAT"
    REST = "REST"
    SLEEP = "SLEEP"
    SOCIALIZE = "SOCIALIZE"


class ActionStatus(StrEnum):
    MOVING_TO_TARGET = "MOVING_TO_TARGET"
    WAITING_TO_START = "WAITING_TO_START"
    IN_PROGRESS = "IN_PROGRESS"


class DecisionUnavailableReason(StrEnum):
    NO_FOOD = "NO_FOOD"
    FOOD_ALREADY_AVAILABLE = "FOOD_ALREADY_AVAILABLE"
    INSUFFICIENT_FUNDS = "INSUFFICIENT_FUNDS"
    OUTSIDE_WORK_WINDOW = "OUTSIDE_WORK_WINDOW"
    NO_SOCIAL_PARTNER = "NO_SOCIAL_PARTNER"


class PersonalityTrait(StrEnum):
    SOCIABILITY = "sociability"
    AMBITION = "ambition"
    RESPONSIBILITY = "responsibility"
    IMPULSIVITY = "impulsivity"
    GENEROSITY = "generosity"


class SocialInteractionPhase(StrEnum):
    APPROACHING = "APPROACHING"
    CONVERSING = "CONVERSING"


class SocialMemoryType(StrEnum):
    CONVERSATION = "CONVERSATION"
    ROMANTIC_RELATIONSHIP_STARTED = "ROMANTIC_RELATIONSHIP_STARTED"
    ROMANTIC_RELATIONSHIP_ENDED = "ROMANTIC_RELATIONSHIP_ENDED"


class RelationshipState(StrEnum):
    NEUTRAL = "NEUTRAL"
    FRIEND = "FRIEND"
    RIVAL = "RIVAL"


class RomanticInterestState(StrEnum):
    NONE = "NONE"
    INTERESTED = "INTERESTED"


class RomanticRelationshipState(StrEnum):
    NONE = "NONE"
    DATING = "DATING"


class RomanticRelationshipTransitionReason(StrEnum):
    CONSISTENT_MUTUAL_HISTORY = "CONSISTENT_MUTUAL_HISTORY"
    MUTUAL_INTEREST_LOST = "MUTUAL_INTEREST_LOST"
    PERSISTENT_NEGATIVE_HISTORY = "PERSISTENT_NEGATIVE_HISTORY"
    RIVALRY = "RIVALRY"
    PROLONGED_DISCONNECTION = "PROLONGED_DISCONNECTION"
    COMBINED_DETERIORATION = "COMBINED_DETERIORATION"


class PersonalGoalType(StrEnum):
    BUILD_SAVINGS = "BUILD_SAVINGS"
    SOCIAL_CONNECTION = "SOCIAL_CONNECTION"
    WORK_STABILITY = "WORK_STABILITY"
    PERSONAL_WELLBEING = "PERSONAL_WELLBEING"
    EXPLORE_SOCIAL_NETWORK = "EXPLORE_SOCIAL_NETWORK"


class PersonalGoalStatus(StrEnum):
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    ABANDONED = "ABANDONED"


class PersonalGoalEndReason(StrEnum):
    TARGET_REACHED = "TARGET_REACHED"
    STALLED = "STALLED"
    DEADLINE_REACHED = "DEADLINE_REACHED"


class HousingDecision(StrEnum):
    STAY = "STAY"
    UPGRADE = "UPGRADE"
    DOWNGRADE = "DOWNGRADE"


class EventType(StrEnum):
    WORLD_STARTED = "WORLD_STARTED"
    WORLD_RESUMED = "WORLD_RESUMED"
    DESTINATION_CHOSEN = "DESTINATION_CHOSEN"
    AGENT_MOVED = "AGENT_MOVED"
    HUNGER_HIGH = "HUNGER_HIGH"
    ENERGY_LOW = "ENERGY_LOW"
    FOOD_PURCHASE_STARTED = "FOOD_PURCHASE_STARTED"
    FOOD_PURCHASED = "FOOD_PURCHASED"
    FOOD_PURCHASE_FAILED = "FOOD_PURCHASE_FAILED"
    FOOD_CONSUMED = "FOOD_CONSUMED"
    MONEY_LOW = "MONEY_LOW"
    FOOD_LOW = "FOOD_LOW"
    WORK_COMMUTE_STARTED = "WORK_COMMUTE_STARTED"
    WORK_STARTED = "WORK_STARTED"
    WORK_FINISHED = "WORK_FINISHED"
    SALARY_RECEIVED = "SALARY_RECEIVED"
    EATING_STARTED = "EATING_STARTED"
    AGENT_ATE = "AGENT_ATE"
    EATING_FINISHED = "EATING_FINISHED"
    REST_STARTED = "REST_STARTED"
    REST_FINISHED = "REST_FINISHED"
    SLEEP_STARTED = "SLEEP_STARTED"
    SLEEP_FINISHED = "SLEEP_FINISHED"
    SOCIAL_APPROACH_STARTED = "SOCIAL_APPROACH_STARTED"
    CONVERSATION_STARTED = "CONVERSATION_STARTED"
    CONVERSATION_FINISHED = "CONVERSATION_FINISHED"
    AFFINITY_CHANGED = "AFFINITY_CHANGED"
    FRIENDSHIP_FORMED = "FRIENDSHIP_FORMED"
    FRIENDSHIP_ENDED = "FRIENDSHIP_ENDED"
    RIVALRY_FORMED = "RIVALRY_FORMED"
    RIVALRY_ENDED = "RIVALRY_ENDED"
    MOOD_CHANGED = "MOOD_CHANGED"
    GOAL_STARTED = "GOAL_STARTED"
    GOAL_COMPLETED = "GOAL_COMPLETED"
    GOAL_ABANDONED = "GOAL_ABANDONED"
    RECURRING_EXPENSE_PAID = "RECURRING_EXPENSE_PAID"
    RECURRING_EXPENSE_MISSED = "RECURRING_EXPENSE_MISSED"
    FINANCIAL_RESERVE_LOW = "FINANCIAL_RESERVE_LOW"
    HOME_CHANGED = "HOME_CHANGED"
    ROMANTIC_INTEREST_FORMED = "ROMANTIC_INTEREST_FORMED"
    ROMANTIC_INTEREST_ENDED = "ROMANTIC_INTEREST_ENDED"
    MUTUAL_ROMANTIC_INTEREST_FORMED = "MUTUAL_ROMANTIC_INTEREST_FORMED"
    MUTUAL_ROMANTIC_INTEREST_ENDED = "MUTUAL_ROMANTIC_INTEREST_ENDED"
    ROMANTIC_RELATIONSHIP_STARTED = "ROMANTIC_RELATIONSHIP_STARTED"
    ROMANTIC_RELATIONSHIP_ENDED = "ROMANTIC_RELATIONSHIP_ENDED"


class StoryCategory(StrEnum):
    WORLD = "world"
    ROUTINE = "routine"
    SURVIVAL = "survival"
    ECONOMY = "economy"
    HOUSING = "housing"
    SOCIAL = "social"
    ROMANCE = "romance"
    PERSONAL_GOAL = "personal_goal"


MoneyCents = Annotated[int, Field(ge=0)]
TraitValue = Annotated[int, Field(ge=0, le=100)]


class WorldTime(BaseModel):
    model_config = ConfigDict(frozen=True)

    day: int = Field(ge=1)
    hour: int = Field(ge=0, le=23)
    minute: int = Field(ge=0, le=59)
    total_minutes: float = Field(ge=0, exclude=True)

    @property
    def label(self) -> str:
        return f"Dia {self.day} · {self.hour:02d}:{self.minute:02d}"


class Location(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    name: str
    kind: LocationKind
    category: LocationCategory
    functions: tuple[LocationFunction, ...]
    x: float
    y: float
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    color: str
    housing_cost_cents: MoneyCents | None = None
    housing_comfort: float | None = Field(default=None, ge=0, le=100)


class Personality(BaseModel):
    model_config = ConfigDict(frozen=True)

    sociability: TraitValue = 50
    ambition: TraitValue = 50
    responsibility: TraitValue = 50
    impulsivity: TraitValue = 50
    generosity: TraitValue = 50


class SocialMemory(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    other_agent_id: str
    event_type: SocialMemoryType = SocialMemoryType.CONVERSATION
    world_timestamp: float = Field(ge=0)
    affinity_delta: float = Field(ge=-10, le=10)
    significance: int = Field(ge=0, le=100)


class SocialRelationship(BaseModel):
    agent_a: str
    agent_b: str
    affinity: float = Field(default=0.0, ge=-100, le=100)
    interaction_count: int = Field(default=0, ge=0)
    state: RelationshipState = RelationshipState.NEUTRAL
    first_interaction_at: float | None = Field(default=None, ge=0)
    last_interaction_at: float | None = Field(default=None, ge=0)
    last_interaction_id: str | None = None
    state_changed_at: float | None = Field(default=None, ge=0)
    last_state_change_interaction_id: str | None = None
    relationship_version: int = Field(default=2, ge=1)

    @model_validator(mode="after")
    def validate_pair(self) -> Self:
        if self.agent_a >= self.agent_b:
            raise ValueError("social relationship ids must be distinct and sorted")
        return self


class RomanticInterest(BaseModel):
    """One agent's directional romantic attraction toward another adult agent."""

    source_agent_id: str
    target_agent_id: str
    attraction: float = Field(default=0.0, ge=0, le=100)
    state: RomanticInterestState = RomanticInterestState.NONE
    interaction_count: int = Field(default=0, ge=0)
    first_interaction_at: float | None = Field(default=None, ge=0)
    last_interaction_at: float | None = Field(default=None, ge=0)
    last_evaluated_interaction_id: str | None = None
    state_changed_at: float | None = Field(default=None, ge=0)
    last_state_change_interaction_id: str | None = None
    mutual_interest_started_at: float | None = Field(default=None, ge=0)
    last_mutual_transition_interaction_id: str | None = None
    last_compatibility: float = Field(default=0.0, ge=0, le=1)
    last_recent_consistency: float = Field(default=0.0, ge=0, le=1)
    last_attraction_delta: float = Field(default=0.0, ge=-10, le=10)
    romantic_version: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def validate_direction(self) -> Self:
        if self.source_agent_id == self.target_agent_id:
            raise ValueError("romantic interest requires two distinct agents")
        return self


class RomanticRelationship(BaseModel):
    """One symmetric formal relationship; directional attraction remains separate."""

    agent_a: str
    agent_b: str
    state: RomanticRelationshipState = RomanticRelationshipState.NONE
    stability: float = Field(default=0.0, ge=0, le=100)
    started_at: float | None = Field(default=None, ge=0)
    ended_at: float | None = Field(default=None, ge=0)
    last_duration_minutes: float | None = Field(default=None, ge=0)
    last_interaction_at: float | None = Field(default=None, ge=0)
    active_interaction_count: int = Field(default=0, ge=0)
    low_stability_interactions: int = Field(default=0, ge=0)
    relationship_count: int = Field(default=0, ge=0)
    last_evaluated_interaction_id: str | None = None
    last_transition_interaction_id: str | None = None
    last_transition_reason: RomanticRelationshipTransitionReason | None = None
    last_quality_target: float = Field(default=0.0, ge=0, le=100)
    last_positive_ratio: float = Field(default=0.0, ge=0, le=1)
    last_negative_ratio: float = Field(default=0.0, ge=0, le=1)
    last_interaction_gap_minutes: float | None = Field(default=None, ge=0)
    last_attraction_a_to_b: float = Field(default=0.0, ge=0, le=100)
    last_attraction_b_to_a: float = Field(default=0.0, ge=0, le=100)
    last_affinity: float = Field(default=0.0, ge=-100, le=100)
    romantic_relationship_version: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def validate_pair(self) -> Self:
        if self.agent_a >= self.agent_b:
            raise ValueError("romantic relationship ids must be distinct and sorted")
        if self.state == RomanticRelationshipState.DATING and self.started_at is None:
            raise ValueError("an active romantic relationship requires a start time")
        return self


class SocialInteraction(BaseModel):
    id: str
    initiator_id: str
    partner_id: str
    phase: SocialInteractionPhase = SocialInteractionPhase.APPROACHING
    reserved_at: float = Field(ge=0)
    conversation_started_at: float | None = Field(default=None, ge=0)
    duration_minutes: float = Field(gt=0)
    rendezvous_x: float
    rendezvous_y: float
    location_id: str | None = None

    @model_validator(mode="after")
    def validate_participants(self) -> Self:
        if self.initiator_id == self.partner_id:
            raise ValueError("a social interaction requires two agents")
        if (
            self.phase == SocialInteractionPhase.CONVERSING
            and self.conversation_started_at is None
        ):
            raise ValueError("a conversation requires its start timestamp")
        return self


class DecisionConsideration(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    score: float = Field(ge=0, le=1)
    weight: float = Field(gt=0)


class PersonalityModifier(BaseModel):
    model_config = ConfigDict(frozen=True)

    trait: PersonalityTrait
    effect: float = Field(ge=-0.2, le=0.2)


class PersonalGoal(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    type: PersonalGoalType
    status: PersonalGoalStatus = PersonalGoalStatus.ACTIVE
    started_at: float = Field(ge=0)
    updated_at: float = Field(ge=0)
    minimum_duration_until: float = Field(ge=0)
    deadline_at: float = Field(ge=0)
    last_progress_at: float = Field(ge=0)
    progress: float = Field(default=0.0, ge=0)
    target: float = Field(gt=0)
    tracked_agent_ids: list[str] = Field(default_factory=list)
    ended_at: float | None = Field(default=None, ge=0)
    end_reason: PersonalGoalEndReason | None = None
    version: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def validate_lifecycle(self) -> Self:
        if self.updated_at < self.started_at:
            raise ValueError("goal updates cannot precede its start")
        if not self.started_at <= self.minimum_duration_until <= self.deadline_at:
            raise ValueError("goal duration bounds must be ordered")
        if self.last_progress_at < self.started_at:
            raise ValueError("goal progress cannot precede its start")
        if len(self.tracked_agent_ids) != len(set(self.tracked_agent_ids)):
            raise ValueError("goal tracked agent ids must be unique")
        if self.status == PersonalGoalStatus.ACTIVE:
            if self.ended_at is not None or self.end_reason is not None:
                raise ValueError("active goals cannot have an end state")
        elif self.ended_at is None or self.end_reason is None:
            raise ValueError("terminal goals require an end timestamp and reason")
        elif self.ended_at < self.started_at:
            raise ValueError("goal ending cannot precede its start")
        return self


class HousingEvaluation(BaseModel):
    """Persistent explanation for a periodic residential decision."""

    model_config = ConfigDict(frozen=True)

    evaluated_at: float = Field(ge=0)
    evaluation_period: int = Field(ge=1)
    decision: HousingDecision
    current_home_id: str
    candidate_home_id: str | None = None
    reason_codes: list[str] = Field(default_factory=list)
    recent_income_cents: MoneyCents
    recent_expense_cents: MoneyCents
    recent_missed_expense_count: int = Field(ge=0)
    current_recurring_cost_cents: MoneyCents
    projected_recurring_cost_cents: MoneyCents
    expected_expense_change_cents: int
    projected_surplus_cents: int
    projected_coverage_ratio: float = Field(ge=0)
    reserve_before_days: float = Field(ge=0)
    reserve_after_days: float = Field(ge=0)
    money_before_cents: MoneyCents
    money_after_moving_cost_cents: MoneyCents
    moving_cost_cents: MoneyCents
    stable_periods: int = Field(ge=0)
    pressure_periods: int = Field(ge=0)
    cooldown_until: float = Field(ge=0)
    active_goal_type: PersonalGoalType | None = None


class ActionDecisionEvaluation(BaseModel):
    model_config = ConfigDict(frozen=True)

    action: ActionType
    available: bool
    base_score: float | None = Field(default=None, ge=0, le=1)
    score: float | None = Field(default=None, ge=0, le=1)
    considerations: list[DecisionConsideration] = Field(default_factory=list)
    personality_modifiers: list[PersonalityModifier] = Field(default_factory=list)
    personality_adjustment: float = Field(default=0.0, ge=-0.25, le=0.25)
    personality_scale: float = Field(default=0.0, ge=0, le=1)
    mood_adjustment: float = Field(default=0.0, ge=-0.1, le=0.1)
    mood_scale: float = Field(default=0.0, ge=0, le=1)
    goal_adjustment: float = Field(default=0.0, ge=-0.1, le=0.1)
    goal_scale: float = Field(default=0.0, ge=0, le=1)
    target_agent_id: str | None = None
    unavailable_reason: DecisionUnavailableReason | None = None

    @model_validator(mode="after")
    def validate_availability(self) -> Self:
        if self.available:
            if (
                self.base_score is None
                or self.score is None
                or self.unavailable_reason is not None
            ):
                raise ValueError("available decisions require base/final scores and no reason")
            modifier_total = sum(item.effect for item in self.personality_modifiers)
            if abs(modifier_total - self.personality_adjustment) > 1e-9:
                raise ValueError("personality modifier effects must match adjustment")
            expected = max(
                0.0,
                min(
                    1.0,
                    self.base_score
                    + modifier_total
                    + self.mood_adjustment
                    + self.goal_adjustment,
                ),
            )
            if abs(expected - self.score) > 1e-9:
                raise ValueError("final score must equal clamped base plus modifiers")
        elif (
            self.base_score is not None
            or self.score is not None
            or self.unavailable_reason is None
            or self.personality_modifiers
            or self.personality_adjustment != 0
            or self.personality_scale != 0
            or self.mood_adjustment != 0
            or self.mood_scale != 0
            or self.goal_adjustment != 0
            or self.goal_scale != 0
        ):
            raise ValueError("unavailable decisions require only an unavailable reason")
        return self


class DecisionEvaluation(BaseModel):
    model_config = ConfigDict(frozen=True)

    evaluated_at: float = Field(ge=0)
    actions: list[ActionDecisionEvaluation]
    chosen_action: ActionType

    @model_validator(mode="after")
    def validate_complete_selection(self) -> Self:
        actions = [evaluation.action for evaluation in self.actions]
        if len(actions) != len(set(actions)) or set(actions) != set(ActionType):
            raise ValueError("decision evaluation must contain every action exactly once")
        chosen = next(
            evaluation
            for evaluation in self.actions
            if evaluation.action == self.chosen_action
        )
        if not chosen.available:
            raise ValueError("chosen action must be available")
        return self


class AgentState(BaseModel):
    id: str
    name: str
    age: int = Field(ge=18, le=100)
    x: float
    y: float
    target_x: float
    target_y: float
    speed: float = Field(gt=0)
    color: str
    activity: str
    destination_id: str | None = None
    home_id: str
    journey_index: int = Field(default=0, ge=0)
    hunger: float = Field(default=20.0, ge=0, le=100)
    energy: float = Field(default=80.0, ge=0, le=100)
    mood: float = Field(default=0.0, ge=-100, le=100)
    mood_baseline: float = Field(default=0.0, ge=-100, le=100)
    mood_updated_at: float = Field(default=0.0, ge=0)
    mood_version: int = Field(default=1, ge=1)
    money_cents: MoneyCents = 7_200
    food_units: int = Field(default=0, ge=0)
    housing_cost_cents: MoneyCents = 0
    housing_comfort: float = Field(default=50.0, ge=0, le=100)
    basic_expense_cents: MoneyCents = 0
    recurring_expense_period_days: int = Field(default=7, ge=1)
    economy_started_at: float = Field(default=0.0, ge=0)
    last_recurring_expense_period: int = Field(default=0, ge=0)
    total_income_cents: MoneyCents = 0
    total_food_expense_cents: MoneyCents = 0
    total_recurring_expense_cents: MoneyCents = 0
    total_moving_expense_cents: MoneyCents = 0
    missed_recurring_expense_count: int = Field(default=0, ge=0)
    financial_reserve_low: bool = False
    housing_mobility_started_at: float = Field(default=0.0, ge=0)
    last_housing_evaluation_period: int = Field(default=0, ge=0)
    housing_stable_periods: int = Field(default=0, ge=0)
    housing_pressure_periods: int = Field(default=0, ge=0)
    housing_evaluation_income_baseline_cents: MoneyCents = 0
    housing_evaluation_food_expense_baseline_cents: MoneyCents = 0
    housing_evaluation_recurring_expense_baseline_cents: MoneyCents = 0
    housing_evaluation_missed_baseline: int = Field(default=0, ge=0)
    home_change_count: int = Field(default=0, ge=0)
    last_housing_evaluation: HousingEvaluation | None = None
    last_home_change: HousingEvaluation | None = None
    economy_version: int = Field(default=0, ge=0)
    personality: Personality = Field(default_factory=Personality)
    profession: str = "Funcionário"
    workplace_id: str = "workplace"
    work_start_minute: int = Field(default=8 * 60, ge=0, lt=24 * 60)
    work_end_minute: int = Field(default=16 * 60, gt=0, le=24 * 60)
    salary_cents: MoneyCents = 1_200
    employment_version: int = Field(default=1, ge=1)
    current_work_day: int | None = Field(default=None, ge=1)
    last_paid_work_day: int = Field(default=0, ge=0)
    current_action: ActionType = ActionType.WANDER
    action_status: ActionStatus = ActionStatus.MOVING_TO_TARGET
    action_started_at: float = Field(default=0.0, ge=0)
    action_execution_started_at: float | None = Field(default=None, ge=0)
    action_duration_minutes: float | None = Field(default=None, gt=0)
    action_progress: float = Field(default=0.0, ge=0, le=1)
    action_effect_applied: bool = False
    social_partner_id: str | None = None
    social_interaction_id: str | None = None
    social_cooldown_until: float = Field(default=0.0, ge=0)
    social_memories: list[SocialMemory] = Field(default_factory=list)
    personal_goal: PersonalGoal | None = None
    goal_selection_count: int = Field(default=0, ge=0)
    goal_available_at: float = Field(default=0.0, ge=0)
    goal_cooldowns: dict[PersonalGoalType, float] = Field(default_factory=dict)
    last_decision: DecisionEvaluation | None = None

    @model_validator(mode="after")
    def validate_work_schedule(self) -> Self:
        if self.work_end_minute <= self.work_start_minute:
            raise ValueError("work_end_minute must be after work_start_minute")
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def recurring_expense_cents(self) -> int:
        return self.housing_cost_cents + self.basic_expense_cents

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total_expense_cents(self) -> int:
        return (
            self.total_food_expense_cents
            + self.total_recurring_expense_cents
            + self.total_moving_expense_cents
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def financial_reserve_days(self) -> float:
        recurring = self.recurring_expense_cents
        if recurring <= 0:
            return 3650.0
        return round(
            min(
                3650.0,
                self.money_cents * self.recurring_expense_period_days / recurring,
            ),
            2,
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def net_worth_cents(self) -> int:
        # Milestone 4A has no owned assets or debt: net worth is liquid cash.
        return self.money_cents


class WorldEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    sequence: int = Field(ge=1)
    type: EventType
    world_time: WorldTime
    agent_ids: list[str] = []
    location_id: str | None = None
    metadata: dict[str, str | int | float | bool | None] = {}
    importance: int = Field(default=20, ge=0, le=100)


class EventScoreComponents(BaseModel):
    model_config = ConfigDict(frozen=True)

    base: float = Field(ge=0, le=100)
    rarity: float = Field(ge=0)
    repetition: float = Field(le=0)
    magnitude: float = Field(ge=0)
    continuity: float = Field(ge=0)


class ScoredEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    event_id: str
    event_sequence: int = Field(ge=1)
    event_type: EventType
    category: StoryCategory
    participant_ids: list[str] = Field(default_factory=list)
    world_timestamp: float = Field(ge=0)
    score: float = Field(ge=0, le=100)
    components: EventScoreComponents
    semantic_key: str
    story_thread_id: str | None = None


class StoryThread(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str
    category: StoryCategory
    participant_ids: list[str] = Field(default_factory=list)
    started_at: float = Field(ge=0)
    last_event_at: float = Field(ge=0)
    event_count: int = Field(ge=1)
    cumulative_score: float = Field(ge=0)
    peak_score: float = Field(ge=0, le=100)
    last_event_type: EventType
    active: bool = True


class EventScoringState(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: int = Field(default=1, ge=1)
    last_scored_sequence: int = Field(default=0, ge=0)
    event_type_counts: dict[str, int] = Field(default_factory=dict)
    recent_scored_events: list[ScoredEvent] = Field(default_factory=list)
    story_threads: list[StoryThread] = Field(default_factory=list)
    expired_thread_count: int = Field(default=0, ge=0)


class WorldSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: str = "0.10"
    seed: int
    time: WorldTime
    map_width: int
    map_height: int
    locations: list[Location]
    agents: list[AgentState]
    relationships: list[SocialRelationship] = Field(default_factory=list)
    romantic_interests: list[RomanticInterest] = Field(default_factory=list)
    romantic_relationships: list[RomanticRelationship] = Field(default_factory=list)
    active_social_interactions: list[SocialInteraction] = Field(default_factory=list)
    events: list[WorldEvent]
    scored_events: list[ScoredEvent] = Field(default_factory=list)
    story_threads: list[StoryThread] = Field(default_factory=list)


class WebSocketEnvelope(BaseModel):
    type: str
    data: WorldSnapshot
