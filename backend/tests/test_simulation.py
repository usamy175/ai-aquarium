from pathlib import Path

import pytest

from ai_aquarium.config import Settings
from ai_aquarium.domain import EventType
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


def settings_for(database_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{database_path.as_posix()}",
        seed=77,
        minutes_per_real_second=5,
        save_interval_seconds=999,
    )


@pytest.mark.asyncio
async def test_step_advances_time_and_moves_agents(tmp_path: Path) -> None:
    engine = SimulationEngine(
        settings_for(tmp_path / "world.db"),
        WorldRepository(f"sqlite:///{(tmp_path / 'world.db').as_posix()}"),
    )
    before = engine.snapshot()

    after = await engine.step(1)

    assert after.time.total_minutes == before.time.total_minutes + 5
    assert any(
        (current.x, current.y) != (previous.x, previous.y)
        for previous, current in zip(before.agents, after.agents, strict=True)
    )


@pytest.mark.asyncio
async def test_arrival_emits_structured_event(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'events.db').as_posix()}"
    engine = SimulationEngine(settings_for(tmp_path / "events.db"), WorldRepository(database_url))
    agent = engine.agents[0]
    agent.target_x = agent.x
    agent.target_y = agent.y

    snapshot = await engine.step(0.1)

    agent_events = [event for event in snapshot.events if event.agent_ids == [agent.id]]
    assert agent_events[0].type == EventType.DESTINATION_CHOSEN
    assert agent_events[1].type == EventType.AGENT_MOVED
