from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LocationKind(StrEnum):
    HOME = "HOME"
    WORKPLACE = "WORKPLACE"
    MARKET = "MARKET"
    BANK = "BANK"
    PARK = "PARK"


class ActionType(StrEnum):
    WANDER = "WANDER"
    WORK = "WORK"
    BUY_FOOD = "BUY_FOOD"
    EAT = "EAT"
    REST = "REST"
    SLEEP = "SLEEP"


class ActionStatus(StrEnum):
    MOVING_TO_TARGET = "MOVING_TO_TARGET"
    WAITING_TO_START = "WAITING_TO_START"
    IN_PROGRESS = "IN_PROGRESS"


class DecisionUnavailableReason(StrEnum):
    NO_FOOD = "NO_FOOD"
    FOOD_ALREADY_AVAILABLE = "FOOD_ALREADY_AVAILABLE"
    INSUFFICIENT_FUNDS = "INSUFFICIENT_FUNDS"
    OUTSIDE_WORK_WINDOW = "OUTSIDE_WORK_WINDOW"


class PersonalityTrait(StrEnum):
    SOCIABILITY = "sociability"
    AMBITION = "ambition"
    RESPONSIBILITY = "responsibility"
    IMPULSIVITY = "impulsivity"
    GENEROSITY = "generosity"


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
    x: float
    y: float
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    color: str


MoneyCents = Annotated[int, Field(ge=0)]
TraitValue = Annotated[int, Field(ge=0, le=100)]


class Personality(BaseModel):
    model_config = ConfigDict(frozen=True)

    sociability: TraitValue = 50
    ambition: TraitValue = 50
    responsibility: TraitValue = 50
    impulsivity: TraitValue = 50
    generosity: TraitValue = 50


class DecisionConsideration(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    score: float = Field(ge=0, le=1)
    weight: float = Field(gt=0)


class PersonalityModifier(BaseModel):
    model_config = ConfigDict(frozen=True)

    trait: PersonalityTrait
    effect: float = Field(ge=-0.2, le=0.2)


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
            expected = max(0.0, min(1.0, self.base_score + modifier_total))
            if abs(expected - self.score) > 1e-9:
                raise ValueError("final score must equal clamped base plus modifiers")
        elif (
            self.base_score is not None
            or self.score is not None
            or self.unavailable_reason is None
            or self.personality_modifiers
            or self.personality_adjustment != 0
            or self.personality_scale != 0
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
    money_cents: MoneyCents = 7_200
    food_units: int = Field(default=0, ge=0)
    personality: Personality = Field(default_factory=Personality)
    profession: str = "Funcionário"
    workplace_id: str = "workplace"
    work_start_minute: int = Field(default=8 * 60, ge=0, lt=24 * 60)
    work_end_minute: int = Field(default=16 * 60, gt=0, le=24 * 60)
    salary_cents: MoneyCents = 1_200
    current_work_day: int | None = Field(default=None, ge=1)
    last_paid_work_day: int = Field(default=0, ge=0)
    current_action: ActionType = ActionType.WANDER
    action_status: ActionStatus = ActionStatus.MOVING_TO_TARGET
    action_started_at: float = Field(default=0.0, ge=0)
    action_execution_started_at: float | None = Field(default=None, ge=0)
    action_duration_minutes: float | None = Field(default=None, gt=0)
    action_progress: float = Field(default=0.0, ge=0, le=1)
    action_effect_applied: bool = False
    last_decision: DecisionEvaluation | None = None

    @model_validator(mode="after")
    def validate_work_schedule(self) -> Self:
        if self.work_end_minute <= self.work_start_minute:
            raise ValueError("work_end_minute must be after work_start_minute")
        return self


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


class WorldSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: str = "0.1"
    seed: int
    time: WorldTime
    map_width: int
    map_height: int
    locations: list[Location]
    agents: list[AgentState]
    events: list[WorldEvent]


class WebSocketEnvelope(BaseModel):
    type: str
    data: WorldSnapshot
