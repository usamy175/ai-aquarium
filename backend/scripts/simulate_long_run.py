import argparse
import asyncio
import json
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from ai_aquarium.config import Settings
from ai_aquarium.domain import ActionType, EventType
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


def average_scores(totals: dict[str, float], counts: Counter[str]) -> dict[str, float]:
    return {
        action: round(total / counts[action], 4)
        for action, total in sorted(totals.items())
        if counts[action]
    }


async def run(days: int = 30) -> dict[str, object]:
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
        action_time_minutes: Counter[str] = Counter()
        action_time_by_agent: dict[str, Counter[str]] = defaultdict(Counter)
        decision_counts: Counter[str] = Counter()
        decisions_by_agent: dict[str, Counter[str]] = defaultdict(Counter)
        decision_score_totals: dict[str, float] = defaultdict(float)
        decision_score_counts: Counter[str] = Counter()
        unavailable_counts: Counter[str] = Counter()
        previous_actions = {agent.id: agent.current_action for agent in engine.agents}
        previous_decisions: dict[str, ActionType | None] = {
            agent.id: None for agent in engine.agents
        }
        last_evaluated_at = {agent.id: -1.0 for agent in engine.agents}
        seen_actions: set[str] = set()
        last_sequence = 0
        min_hunger, max_hunger = 100.0, 0.0
        min_energy, max_energy = 100.0, 0.0
        max_timed_action_age = 0.0
        purchased_units = consumed_units = purchase_cost_cents = 0
        minimum_money_cents = maximum_money_cents = settings.initial_agent_money_cents
        salary_income_cents = 0
        paid_work_days: set[tuple[str, int]] = set()
        duplicate_salary_payments = 0
        agents_that_reached_zero_money: set[str] = set()
        agents_that_reached_zero_food: set[str] = set()
        hunger_critical_agents: set[str] = set()
        energy_critical_agents: set[str] = set()
        hunger_critical_observations = energy_critical_observations = 0
        invalid_state_observations = invalid_decision_observations = 0
        committed_action_interruptions = 0
        decision_changes: Counter[str] = Counter()
        step_minutes = settings.minutes_per_real_second

        for _ in range(days * 24 * 12):
            snapshot = await engine.step(1)
            new_events = sorted(
                (event for event in snapshot.events if event.sequence > last_sequence),
                key=lambda event: event.sequence,
            )
            for event in new_events:
                event_counts[event.type.value] += 1
                if event.type == EventType.FOOD_PURCHASED:
                    purchased_units += int(event.metadata["quantity"])
                    purchase_cost_cents += int(event.metadata["total_price_cents"])
                if event.type == EventType.FOOD_CONSUMED:
                    consumed_units += int(event.metadata["quantity"])
                if event.type == EventType.SALARY_RECEIVED and event.agent_ids:
                    salary_income_cents += int(event.metadata["salary_cents"])
                    payment_key = (event.agent_ids[0], int(event.metadata["work_day"]))
                    if payment_key in paid_work_days:
                        duplicate_salary_payments += 1
                    paid_work_days.add(payment_key)
                if event.agent_ids and event.type in {
                    EventType.EATING_FINISHED,
                    EventType.REST_FINISHED,
                    EventType.SLEEP_FINISHED,
                    EventType.WORK_FINISHED,
                }:
                    completions_by_agent[event.agent_ids[0]][event.type.value] += 1
                last_sequence = max(last_sequence, event.sequence)

            for agent in snapshot.agents:
                action = agent.current_action.value
                seen_actions.add(action)
                action_time_minutes[action] += step_minutes
                action_time_by_agent[agent.id][action] += step_minutes
                min_hunger, max_hunger = (
                    min(min_hunger, agent.hunger),
                    max(max_hunger, agent.hunger),
                )
                min_energy, max_energy = (
                    min(min_energy, agent.energy),
                    max(max_energy, agent.energy),
                )
                minimum_money_cents = min(minimum_money_cents, agent.money_cents)
                maximum_money_cents = max(maximum_money_cents, agent.money_cents)
                if agent.money_cents == 0:
                    agents_that_reached_zero_money.add(agent.id)
                if agent.food_units == 0:
                    agents_that_reached_zero_food.add(agent.id)
                if agent.hunger >= 95:
                    hunger_critical_observations += 1
                    hunger_critical_agents.add(agent.id)
                if agent.energy <= 10:
                    energy_critical_observations += 1
                    energy_critical_agents.add(agent.id)
                if (
                    (agent.current_action == ActionType.WORK)
                    != (agent.current_work_day is not None)
                    or agent.last_paid_work_day > snapshot.time.day
                    or agent.money_cents < 0
                    or agent.food_units < 0
                ):
                    invalid_state_observations += 1

                previous_action = previous_actions[agent.id]
                if previous_action != agent.current_action:
                    action_switches[agent.id] += 1
                    if (
                        previous_action != ActionType.WANDER
                        and agent.current_action != ActionType.WANDER
                    ):
                        committed_action_interruptions += 1
                    previous_actions[agent.id] = agent.current_action
                if agent.current_action != ActionType.WANDER:
                    max_timed_action_age = max(
                        max_timed_action_age,
                        snapshot.time.total_minutes - agent.action_started_at,
                    )

                evaluation = agent.last_decision
                if evaluation is not None and evaluation.evaluated_at > last_evaluated_at[agent.id]:
                    last_evaluated_at[agent.id] = evaluation.evaluated_at
                    chosen = evaluation.chosen_action.value
                    decision_counts[chosen] += 1
                    decisions_by_agent[agent.id][chosen] += 1
                    if (
                        previous_decisions[agent.id] is not None
                        and previous_decisions[agent.id] != evaluation.chosen_action
                    ):
                        decision_changes[agent.id] += 1
                    previous_decisions[agent.id] = evaluation.chosen_action
                    for candidate in evaluation.actions:
                        if candidate.available:
                            if candidate.score is None:
                                invalid_decision_observations += 1
                            else:
                                decision_score_totals[candidate.action.value] += candidate.score
                                decision_score_counts[candidate.action.value] += 1
                        else:
                            reason = candidate.unavailable_reason
                            if candidate.score is not None or reason is None:
                                invalid_decision_observations += 1
                            else:
                                unavailable_counts[f"{candidate.action.value}:{reason.value}"] += 1
                    selected = next(
                        candidate
                        for candidate in evaluation.actions
                        if candidate.action == evaluation.chosen_action
                    )
                    if not selected.available:
                        invalid_decision_observations += 1

        eating_agents = sum(
            counts[EventType.EATING_FINISHED.value] > 0 for counts in completions_by_agent.values()
        )
        sleeping_agents = sum(
            counts[EventType.SLEEP_FINISHED.value] > 0 for counts in completions_by_agent.values()
        )
        working_agents = sum(
            counts[EventType.WORK_FINISHED.value] > 0 for counts in completions_by_agent.values()
        )
        total_decisions = sum(decision_counts.values())
        dominant_choice_share = max(decision_counts.values()) / total_decisions
        summary: dict[str, object] = {
            "simulated_days": days,
            "agents": len(engine.agents),
            "seen_actions": sorted(seen_actions),
            "event_counts": dict(sorted(event_counts.items())),
            "utility_ai": {
                "evaluations": total_decisions,
                "chosen_actions": dict(sorted(decision_counts.items())),
                "average_available_scores": average_scores(
                    decision_score_totals, decision_score_counts
                ),
                "unavailable_reasons": dict(sorted(unavailable_counts.items())),
                "decision_changes": sum(decision_changes.values()),
                "dominant_choice_share": round(dominant_choice_share, 4),
                "invalid_decisions": invalid_decision_observations,
                "per_agent_choices": {
                    agent_id: dict(sorted(counts.items()))
                    for agent_id, counts in sorted(decisions_by_agent.items())
                },
            },
            "behavior": {
                "action_time_minutes": dict(sorted(action_time_minutes.items())),
                "max_action_switches_per_agent": max(action_switches.values()),
                "committed_action_interruptions": committed_action_interruptions,
                "max_timed_action_age_minutes": round(max_timed_action_age, 2),
                "per_agent_action_time_minutes": {
                    agent_id: dict(sorted(counts.items()))
                    for agent_id, counts in sorted(action_time_by_agent.items())
                },
            },
            "agents_that_finished_eating": eating_agents,
            "agents_that_finished_sleeping": sleeping_agents,
            "agents_that_finished_working": working_agents,
            "needs": {
                "hunger_range": [round(min_hunger, 2), round(max_hunger, 2)],
                "energy_range": [round(min_energy, 2), round(max_energy, 2)],
                "hunger_critical_observations": hunger_critical_observations,
                "energy_critical_observations": energy_critical_observations,
                "agents_with_critical_hunger": len(hunger_critical_agents),
                "agents_with_critical_energy": len(energy_critical_agents),
            },
            "resource_totals": {
                "initial_money_cents": settings.initial_agent_money_cents * len(engine.agents),
                "final_money_cents": sum(agent.money_cents for agent in engine.agents),
                "purchase_cost_cents": purchase_cost_cents,
                "salary_income_cents": salary_income_cents,
                "completed_work_shifts": event_counts[EventType.WORK_FINISHED.value],
                "salary_payments": event_counts[EventType.SALARY_RECEIVED.value],
                "purchased_food_units": purchased_units,
                "consumed_food_units": consumed_units,
                "final_food_units": sum(agent.food_units for agent in engine.agents),
                "minimum_agent_money_cents": minimum_money_cents,
                "maximum_agent_money_cents": maximum_money_cents,
                "agents_that_reached_zero_money": len(agents_that_reached_zero_money),
                "agents_that_reached_zero_food": len(agents_that_reached_zero_food),
                "duplicate_salary_payments": duplicate_salary_payments,
                "invalid_state_observations": invalid_state_observations,
            },
        }
        await engine.stop()

        expected_actions = {action.value for action in ActionType}
        if seen_actions != expected_actions:
            raise RuntimeError(f"missing actions: {expected_actions - seen_actions}")
        if (
            eating_agents != len(engine.agents)
            or sleeping_agents != len(engine.agents)
            or working_agents != len(engine.agents)
        ):
            raise RuntimeError("not every agent completed eating, sleeping, and working")
        if event_counts[EventType.REST_FINISHED.value] == 0:
            raise RuntimeError("no agent completed resting")
        if (
            event_counts[EventType.FOOD_PURCHASED.value] == 0
            or event_counts[EventType.FOOD_CONSUMED.value] == 0
        ):
            raise RuntimeError("food purchase or consumption was not observed")
        if (
            event_counts[EventType.WORK_FINISHED.value]
            != event_counts[EventType.SALARY_RECEIVED.value]
        ):
            raise RuntimeError("completed shifts and salary payments diverged")
        if duplicate_salary_payments:
            raise RuntimeError("a work day was paid more than once")
        if max_timed_action_age >= 12 * 60:
            raise RuntimeError("an agent appears stuck in a timed action")
        if max(action_switches.values()) >= days * 8:
            raise RuntimeError("action switching is unexpectedly frequent")
        if committed_action_interruptions:
            raise RuntimeError("a committed action was interrupted")
        if invalid_decision_observations:
            raise RuntimeError("an invalid Utility AI evaluation was observed")
        if not (0 <= min_hunger <= max_hunger <= 100) or not (0 <= min_energy <= max_energy <= 100):
            raise RuntimeError("needs left their domain bounds")
        expected_money = (
            settings.initial_agent_money_cents * len(engine.agents)
            + salary_income_cents
            - purchase_cost_cents
        )
        if sum(agent.money_cents for agent in engine.agents) != expected_money:
            raise RuntimeError("money conservation failed")
        expected_food = (
            purchased_units
            + settings.initial_agent_food_units * len(engine.agents)
            - consumed_units
        )
        if sum(agent.food_units for agent in engine.agents) != expected_food:
            raise RuntimeError("food conservation failed")
        if invalid_state_observations:
            raise RuntimeError("invalid work/resource state was observed")
        return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate a long AI Aquarium run")
    parser.add_argument("--days", type=int, default=30)
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    print(json.dumps(asyncio.run(run(arguments.days)), ensure_ascii=False, indent=2))
