import asyncio
import json
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from ai_aquarium.config import Settings
from ai_aquarium.domain import ActionType, EventType
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


async def run(days: int = 12) -> dict[str, object]:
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
        purchased_units = 0
        consumed_units = 0
        purchase_cost_cents = 0
        minimum_money_cents = settings.initial_agent_money_cents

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
                if event.type == EventType.FOOD_PURCHASED:
                    purchased_units += int(event.metadata["quantity"])
                    purchase_cost_cents += int(event.metadata["total_price_cents"])
                if event.type == EventType.FOOD_CONSUMED:
                    consumed_units += int(event.metadata["quantity"])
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
                minimum_money_cents = min(minimum_money_cents, agent.money_cents)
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
            "resource_totals": {
                "initial_money_cents": (
                    settings.initial_agent_money_cents * len(engine.agents)
                ),
                "final_money_cents": sum(agent.money_cents for agent in engine.agents),
                "purchase_cost_cents": purchase_cost_cents,
                "purchased_food_units": purchased_units,
                "consumed_food_units": consumed_units,
                "final_food_units": sum(agent.food_units for agent in engine.agents),
                "minimum_agent_money_cents": minimum_money_cents,
                "agents_without_money": sum(
                    agent.money_cents == 0 for agent in engine.agents
                ),
            },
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
        if event_counts[EventType.FOOD_PURCHASED.value] == 0:
            raise RuntimeError("no agent purchased food")
        if event_counts[EventType.FOOD_CONSUMED.value] == 0:
            raise RuntimeError("no agent consumed food")
        if max_timed_action_age >= 12 * 60:
            raise RuntimeError("an agent appears stuck in a timed action")
        if max(action_switches.values()) >= days * 8:
            raise RuntimeError("action switching is unexpectedly frequent")
        if not (0 <= min_hunger <= max_hunger <= 100):
            raise RuntimeError("hunger left its domain bounds")
        if not (0 <= min_energy <= max_energy <= 100):
            raise RuntimeError("energy left its domain bounds")
        expected_money = (
            settings.initial_agent_money_cents * len(engine.agents)
            - purchase_cost_cents
        )
        if sum(agent.money_cents for agent in engine.agents) != expected_money:
            raise RuntimeError("money conservation failed")
        if sum(agent.food_units for agent in engine.agents) != (
            purchased_units + settings.initial_agent_food_units * len(engine.agents)
            - consumed_units
        ):
            raise RuntimeError("food conservation failed")
        if any(agent.money_cents < 0 or agent.food_units < 0 for agent in engine.agents):
            raise RuntimeError("resources left their domain bounds")
        return summary


if __name__ == "__main__":
    print(json.dumps(asyncio.run(run()), ensure_ascii=False, indent=2))
