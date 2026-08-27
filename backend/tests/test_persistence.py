from pathlib import Path

from ai_aquarium.clock import WorldClock
from ai_aquarium.domain import EventType
from ai_aquarium.events import EventFactory
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.world import create_agents, create_locations


def test_repository_round_trip(tmp_path: Path) -> None:
    repository = WorldRepository(f"sqlite:///{(tmp_path / 'round-trip.db').as_posix()}")
    locations = create_locations()
    agents = create_agents(42, locations)
    event = EventFactory().create(
        EventType.WORLD_STARTED,
        WorldClock().snapshot(),
        metadata={"message": "Aquário iniciado"},
        importance=55,
    )

    repository.save(
        seed=42,
        total_minutes=365,
        event_sequence=1,
        agents=agents,
        new_events=[event],
    )
    loaded = repository.load()

    assert loaded is not None
    assert loaded.seed == 42
    assert loaded.total_minutes == 365
    assert loaded.agents[0] == agents[0]
    assert loaded.events == [event]
