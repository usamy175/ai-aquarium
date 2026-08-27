from collections import Counter
from pathlib import Path

import pytest

from ai_aquarium.config import Settings
from ai_aquarium.domain import ActionType, EventType
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


@pytest.mark.asyncio
async def test_agents_remain_stable_across_five_simulated_days(tmp_path: Path) -> None:
    database_url = f"sqlite:///{(tmp_path / 'long-run.db').as_posix()}"
    settings = Settings(
        database_url=database_url,
        seed=2026,
        save_interval_seconds=10_000,
        recent_event_limit=500,
    )
    engine = SimulationEngine(settings, WorldRepository(database_url))
    event_counts: Counter[EventType] = Counter()
    seen_actions: set[ActionType] = set()
    last_sequence = 0
    max_timed_action_age = 0.0
    purchased_units = 0
    consumed_units = 0
    purchase_cost_cents = 0
    salary_income_cents = 0

    steps = 5 * 24 * 12  # five simulated days at five minutes per step
    for _ in range(steps):
        snapshot = await engine.step(1)
        for event in reversed(snapshot.events):
            if event.sequence > last_sequence:
                event_counts[event.type] += 1
                if event.type == EventType.FOOD_PURCHASED:
                    purchased_units += int(event.metadata["quantity"])
                    purchase_cost_cents += int(event.metadata["total_price_cents"])
                if event.type == EventType.FOOD_CONSUMED:
                    consumed_units += int(event.metadata["quantity"])
                if event.type == EventType.SALARY_RECEIVED:
                    salary_income_cents += int(event.metadata["salary_cents"])
                last_sequence = max(last_sequence, event.sequence)
        for agent in snapshot.agents:
            seen_actions.add(agent.current_action)
            assert 0 <= agent.hunger <= 100
            assert 0 <= agent.energy <= 100
            assert agent.money_cents >= 0
            assert agent.food_units >= 0
            if agent.current_action != ActionType.WANDER:
                max_timed_action_age = max(
                    max_timed_action_age,
                    snapshot.time.total_minutes - agent.action_started_at,
                )

    assert set(ActionType).issubset(seen_actions)
    assert event_counts[EventType.FOOD_PURCHASED] > 0
    assert event_counts[EventType.FOOD_CONSUMED] > 0
    assert event_counts[EventType.EATING_FINISHED] > 0
    assert event_counts[EventType.REST_FINISHED] > 0
    assert event_counts[EventType.SLEEP_FINISHED] > 0
    assert sum(agent.money_cents for agent in snapshot.agents) == (
        72_000 + salary_income_cents - purchase_cost_cents
    )
    assert sum(agent.food_units for agent in snapshot.agents) == purchased_units - consumed_units
    assert max_timed_action_age < 12 * 60
