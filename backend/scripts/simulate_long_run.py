import asyncio
import json
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from ai_aquarium.config import Settings
from ai_aquarium.domain import ActionType, EventType
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


async def run(days: int = 7) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="ai-aquarium-long-run-") as temporary_dir:
        database_path = Path(temporary_dir) / "world.db"
        database_url = f"sqlite:///{database_path.as_posix()}"
        settings = Settings(
            database_url=database_url,
            seed=2026,
            save_interval_seconds=10_000,
            recent_event_limit=500,
        )
        engine = SimulationEngine(settings, WorldRepository(database_url))
        event_counts: Counter[str] = Counter()
        completions_by_agent: dict[str, Counter[str]] = defaultdict(Counter)
        action_switches: Counter[str] = Counter()
        previous_actions = {
            agent.id: agent.current_action for agent in engine.agents
        }
        seen_actions: set[str] = set()
        last_sequence = 0
        min_hunger = 100.0
        max_hunger = 0.0
        min_energy = 100.0
        max_energy = 0.0
        max_timed_action_age = 0.0

        for _ in range(days * 24 * 12):
            snapshot = await engine.step(1)
            new_events = sorted(
                (
                    event
                    for event in snapshot.events
                    if event.sequence > last_sequence
                ),
                key=lambda event: event.sequence,
            )
            for event in new_events:
                event_counts[event.type.value] += 1
                if event.agent_ids and event.type in {
                    EventType.EATING_FINISHED,
                    EventType.REST_FINISHED,
                    EventType.SLEEP_FINISHED,
                }:
                    completions_by_agent[event.agent_ids[0]][event.type.value] += 1
                last_sequence = max(last_sequence, event.sequence)

            for agent in snapshot.agents:
                seen_actions.add(agent.current_action.value)
                min_hunger = min(min_hunger, agent.hunger)
                max_hunger = max(max_hunger, agent.hunger)
                min_energy = min(min_energy, agent.energy)
                max_energy = max(max_energy, agent.energy)
                if previous_actions[agent.id] != agent.current_action:
                    action_switches[agent.id] += 1
                    previous_actions[agent.id] = agent.current_action
                if agent.current_action != ActionType.WANDER:
                    max_timed_action_age = max(
                        max_timed_action_age,
                        snapshot.time.total_minutes - agent.action_started_at,
                    )

        eating_agents = sum(
            counts[EventType.EATING_FINISHED.value] > 0
            for counts in completions_by_agent.values()
        )
        sleeping_agents = sum(
            counts[EventType.SLEEP_FINISHED.value] > 0
            for counts in completions_by_agent.values()
        )
        summary: dict[str, object] = {
            "simulated_days": days,
            "agents": len(engine.agents),
            "seen_actions": sorted(seen_actions),
            "event_counts": dict(sorted(event_counts.items())),
            "agents_that_finished_eating": eating_agents,
            "agents_that_finished_sleeping": sleeping_agents,
            "need_ranges": {
                "hunger": [round(min_hunger, 2), round(max_hunger, 2)],
                "energy": [round(min_energy, 2), round(max_energy, 2)],
            },
            "max_timed_action_age_minutes": round(max_timed_action_age, 2),
            "max_action_switches_per_agent": max(action_switches.values()),
        }
        await engine.stop()

        expected_actions = {action.value for action in ActionType}
        if seen_actions != expected_actions:
            raise RuntimeError(f"missing actions: {expected_actions - seen_actions}")
        if eating_agents != len(engine.agents):
            raise RuntimeError("not every agent completed eating")
        if sleeping_agents != len(engine.agents):
            raise RuntimeError("not every agent completed sleeping")
        if event_counts[EventType.REST_FINISHED.value] == 0:
            raise RuntimeError("no agent completed resting")
        if max_timed_action_age >= 12 * 60:
            raise RuntimeError("an agent appears stuck in a timed action")
        if max(action_switches.values()) >= days * 8:
            raise RuntimeError("action switching is unexpectedly frequent")
        if not (0 <= min_hunger <= max_hunger <= 100):
            raise RuntimeError("hunger left its domain bounds")
        if not (0 <= min_energy <= max_energy <= 100):
            raise RuntimeError("energy left its domain bounds")
        return summary


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), ensure_ascii=False, indent=2))
