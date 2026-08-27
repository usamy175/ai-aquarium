from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class LocationKind(StrEnum):
    HOME = "HOME"
    WORKPLACE = "WORKPLACE"
    MARKET = "MARKET"
    BANK = "BANK"
    PARK = "PARK"


class EventType(StrEnum):
    WORLD_STARTED = "WORLD_STARTED"
    WORLD_RESUMED = "WORLD_RESUMED"
    DESTINATION_CHOSEN = "DESTINATION_CHOSEN"
    AGENT_MOVED = "AGENT_MOVED"
    HUNGER_HIGH = "HUNGER_HIGH"
    ENERGY_LOW = "ENERGY_LOW"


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
