from collections.abc import Mapping

from ai_aquarium.domain import EventType, WorldEvent, WorldTime

EventMetadata = Mapping[str, str | int | float | bool | None]


class EventFactory:
    """Creates stable, ordered domain events without leaking string literals."""

    def __init__(self, sequence: int = 0) -> None:
        self._sequence = sequence

    @property
    def sequence(self) -> int:
        return self._sequence

    def create(
        self,
        event_type: EventType,
        world_time: WorldTime,
        *,
        agent_ids: list[str] | None = None,
        location_id: str | None = None,
        metadata: EventMetadata | None = None,
        importance: int = 20,
    ) -> WorldEvent:
        self._sequence += 1
        return WorldEvent(
            id=f"evt-{self._sequence:010d}",
            sequence=self._sequence,
            type=event_type,
            world_time=world_time,
            agent_ids=agent_ids or [],
            location_id=location_id,
            metadata=dict(metadata or {}),
            importance=importance,
        )
