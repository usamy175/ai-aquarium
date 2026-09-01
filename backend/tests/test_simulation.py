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


@pytest.mark.asyncio
async def test_step_updates_needs_and_broadcasts_them(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'sync.db').as_posix()}"
    engine = SimulationEngine(settings_for(tmp_path / "sync.db"), WorldRepository(database_url))
    queue = engine.subscribe()
    before = engine.agents[0].model_copy(deep=True)

    snapshot = await engine.step(12)
    envelope = await queue.get()

    assert snapshot.agents[0].hunger > before.hunger
    assert snapshot.agents[0].energy < before.energy
    assert envelope.data.agents[0].hunger == snapshot.agents[0].hunger
    assert envelope.data.agents[0].energy == snapshot.agents[0].energy


@pytest.mark.asyncio
async def test_need_threshold_crossings_become_structured_events(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'thresholds.db').as_posix()}"
    engine = SimulationEngine(
        settings_for(tmp_path / "thresholds.db"), WorldRepository(database_url)
    )
    agent = engine.agents[0]
    agent.hunger = 74.9
    agent.energy = 25.1

    snapshot = await engine.step(1)
    event_types = {
        event.type for event in snapshot.events if event.agent_ids == [agent.id]
    }

    assert EventType.HUNGER_HIGH in event_types
    assert EventType.ENERGY_LOW in event_types


@pytest.mark.asyncio
async def test_every_emitted_event_is_observed_once_by_event_scoring(
    tmp_path: Path,
) -> None:
    database_url = f"sqlite:///{(tmp_path / 'scored-events.db').as_posix()}"
    engine = SimulationEngine(
        settings_for(tmp_path / "scored-events.db"), WorldRepository(database_url)
    )
    agent = engine.agents[0]
    agent.target_x = agent.x
    agent.target_y = agent.y

    snapshot = await engine.step(0.1)
    scored_by_event_id = {item.event_id: item for item in snapshot.scored_events}

    assert {event.id for event in snapshot.events} == set(scored_by_event_id)
    assert all(
        scored_by_event_id[event.id].event_type == event.type
        for event in snapshot.events
    )
