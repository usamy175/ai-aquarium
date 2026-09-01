import argparse
import asyncio
import json
import math
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from statistics import pstdev

from ai_aquarium.config import Settings
from ai_aquarium.domain import (
    ActionType,
    EventType,
    LocationFunction,
    PersonalGoalStatus,
    RelationshipState,
    RomanticInterestState,
    RomanticRelationshipState,
)
from ai_aquarium.economy import HOUSING_PROFILES
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine

COMPLETION_ACTIONS = {
    EventType.FOOD_PURCHASED: ActionType.BUY_FOOD,
    EventType.FOOD_PURCHASE_FAILED: ActionType.BUY_FOOD,
    EventType.EATING_FINISHED: ActionType.EAT,
    EventType.REST_FINISHED: ActionType.REST,
    EventType.SLEEP_FINISHED: ActionType.SLEEP,
    EventType.WORK_FINISHED: ActionType.WORK,
    EventType.CONVERSATION_FINISHED: ActionType.SOCIALIZE,
}


def average_scores(totals: dict[str, float], counts: Counter[str]) -> dict[str, float]:
    return {
        action: round(total / counts[action], 4)
        for action, total in sorted(totals.items())
        if counts[action]
    }


def pearson(values: list[tuple[float, float]]) -> float | None:
    if len(values) < 2:
        return None
    x_mean = sum(x for x, _ in values) / len(values)
    y_mean = sum(y for _, y in values) / len(values)
    numerator = sum((x - x_mean) * (y - y_mean) for x, y in values)
    x_variance = sum((x - x_mean) ** 2 for x, _ in values)
    y_variance = sum((y - y_mean) ** 2 for _, y in values)
    denominator = math.sqrt(x_variance * y_variance)
    return round(numerator / denominator, 4) if denominator else None


def normalized_entropy(counts: Counter[str]) -> float:
    total = sum(counts.values())
    if not total:
        return 0.0
    entropy = -sum(
        (count / total) * math.log(count / total)
        for count in counts.values()
        if count
    )
    return round(entropy / math.log(len(ActionType)), 4)


async def run(days: int = 30, seed: int = 2026) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="ai-aquarium-long-run-") as temporary_dir:
        database_path = Path(temporary_dir) / "world.db"
        database_url = f"sqlite:///{database_path.as_posix()}"
        settings = Settings(
            database_url=database_url,
            seed=seed,
            save_interval_seconds=10_000,
            recent_event_limit=500,
        )
        engine = SimulationEngine(settings, WorldRepository(database_url))
        event_counts: Counter[str] = Counter()
        completions_by_agent: dict[str, Counter[str]] = defaultdict(Counter)
        conversations_by_agent: Counter[str] = Counter()
        conversation_pairs: Counter[str] = Counter()
        conversations_by_location: Counter[str] = Counter()
        workplace_conversation_cohorts: Counter[str] = Counter()
        same_workplace_conversations: Counter[str] = Counter()
        workplace_pairs: dict[str, set[str]] = defaultdict(set)
        cross_workplace_conversations: Counter[str] = Counter()
        partners_by_agent: dict[str, set[str]] = defaultdict(set)
        conversation_delta_signs: Counter[str] = Counter()
        conversations_by_relationship_state: Counter[str] = Counter()
        bond_transition_counts: Counter[str] = Counter()
        friendship_formation_ages: list[float] = []
        rivalry_formation_ages: list[float] = []
        friendship_durations: list[float] = []
        rivalry_durations: list[float] = []
        bond_transition_records: list[dict[str, object]] = []
        romantic_transition_counts: Counter[str] = Counter()
        romantic_transition_records: list[dict[str, object]] = []
        seen_romantic_transition_keys: set[tuple[str, ...]] = set()
        duplicate_romantic_transition_events = 0
        romantic_relationship_transition_counts: Counter[str] = Counter()
        romantic_relationship_transition_records: list[dict[str, object]] = []
        seen_romantic_relationship_transition_keys: set[tuple[str, ...]] = set()
        duplicate_romantic_relationship_transition_events = 0
        active_dating_partner_by_agent: dict[str, str] = {}
        dating_pair_conversations: Counter[str] = Counter()
        third_party_conversations_while_dating: Counter[str] = Counter()
        formation_mutual_interest_durations: list[float] = []
        ended_relationship_durations: list[float] = []
        invalid_romantic_relationship_observations = 0
        romantic_relationship_daily_trajectories: dict[
            str, list[dict[str, int | float | str]]
        ] = defaultdict(list)
        romantic_daily_trajectories: dict[
            str, list[dict[str, int | float | str]]
        ] = defaultdict(list)
        social_component_totals: dict[str, float] = defaultdict(float)
        mood_totals: Counter[str] = Counter()
        mood_observations: Counter[str] = Counter()
        mood_band_counts: Counter[str] = Counter()
        min_mood_by_agent = {agent.id: 100.0 for agent in engine.agents}
        max_mood_by_agent = {agent.id: -100.0 for agent in engine.agents}
        mood_event_causes: Counter[str] = Counter()
        mood_event_records: list[dict[str, object]] = []
        mood_adjustment_totals: Counter[str] = Counter()
        mood_adjustment_counts: Counter[str] = Counter()
        mood_adjustment_signs: dict[str, Counter[str]] = defaultdict(Counter)
        chosen_mood_adjustment_totals: Counter[str] = Counter()
        mood_changed_choices: Counter[str] = Counter()
        mood_daily_trajectories: dict[str, list[float]] = defaultdict(list)
        goal_started_by_type: Counter[str] = Counter()
        goal_completed_by_type: Counter[str] = Counter()
        goal_abandoned_by_type: Counter[str] = Counter()
        goal_transitions: list[dict[str, object]] = []
        goal_history_by_agent: dict[str, list[dict[str, object]]] = defaultdict(list)
        goal_adjustment_totals: Counter[str] = Counter()
        goal_adjustment_counts: Counter[str] = Counter()
        goal_adjustment_signs: dict[str, Counter[str]] = defaultdict(Counter)
        chosen_goal_adjustment_totals: Counter[str] = Counter()
        goal_changed_choices: Counter[str] = Counter()
        seen_goal_terminal_ids: set[str] = set()
        duplicate_goal_terminal_events = 0
        invalid_goal_observations = 0
        extreme_mood_started_at: dict[str, float | None] = {
            agent.id: None for agent in engine.agents
        }
        max_extreme_mood_duration = 0.0
        action_switches: Counter[str] = Counter()
        action_time_minutes: Counter[str] = Counter()
        action_time_by_agent: dict[str, Counter[str]] = defaultdict(Counter)
        decision_counts: Counter[str] = Counter()
        decisions_by_agent: dict[str, Counter[str]] = defaultdict(Counter)
        decision_score_totals: dict[str, float] = defaultdict(float)
        decision_score_counts: Counter[str] = Counter()
        chosen_base_score_totals: Counter[str] = Counter()
        chosen_final_score_totals: Counter[str] = Counter()
        chosen_adjustment_totals: Counter[str] = Counter()
        chosen_adjustment_absolute_totals: Counter[str] = Counter()
        personality_modifier_counts: Counter[str] = Counter()
        hunger_totals: Counter[str] = Counter()
        energy_totals: Counter[str] = Counter()
        need_observations: Counter[str] = Counter()
        min_hunger_by_agent = {agent.id: 100.0 for agent in engine.agents}
        max_hunger_by_agent = {agent.id: 0.0 for agent in engine.agents}
        min_energy_by_agent = {agent.id: 100.0 for agent in engine.agents}
        max_energy_by_agent = {agent.id: 0.0 for agent in engine.agents}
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
        salary_income_by_agent: Counter[str] = Counter()
        salary_income_by_workplace: Counter[str] = Counter()
        recurring_expense_cents = 0
        moving_expense_cents = 0
        recurring_expense_by_agent: Counter[str] = Counter()
        moving_expense_by_agent: Counter[str] = Counter()
        missed_expenses_by_agent: Counter[str] = Counter()
        applied_expense_periods: set[tuple[str, int]] = set()
        duplicate_recurring_expenses = 0
        home_changes_by_direction: Counter[str] = Counter()
        home_changes_by_agent: Counter[str] = Counter()
        applied_home_change_periods: set[tuple[str, int]] = set()
        duplicate_home_changes = 0
        minimum_reserve_days = min(
            agent.financial_reserve_days for agent in engine.agents
        )
        economy_daily_trajectories: dict[str, list[dict[str, int | float]]] = (
            defaultdict(list)
        )
        shifts_by_workplace: Counter[str] = Counter()
        paid_work_days: set[tuple[str, int]] = set()
        duplicate_salary_payments = 0
        agents_that_reached_zero_money: set[str] = set()
        agents_that_reached_zero_food: set[str] = set()
        hunger_critical_agents: set[str] = set()
        energy_critical_agents: set[str] = set()
        hunger_critical_observations = energy_critical_observations = 0
        invalid_state_observations = invalid_decision_observations = 0
        committed_action_interruptions = 0
        interruption_transitions: Counter[str] = Counter()
        social_action_interruptions = 0
        invalid_social_observations = 0
        max_social_action_age = 0.0
        decision_changes: Counter[str] = Counter()
        step_minutes = settings.minutes_per_real_second
        agents_by_id = {agent.id: agent for agent in engine.agents}
        initial_home_by_agent = {
            agent.id: agent.home_id for agent in engine.agents
        }
        valid_workplace_ids = {
            location.id
            for location in engine.locations
            if LocationFunction.WORKPLACE in location.functions
        }

        for step_index in range(days * 24 * 12):
            snapshot = await engine.step(1)
            completed_actions_this_step: dict[str, set[ActionType]] = defaultdict(set)
            new_events = sorted(
                (event for event in snapshot.events if event.sequence > last_sequence),
                key=lambda event: event.sequence,
            )
            for event in new_events:
                event_counts[event.type.value] += 1
                completed_action = COMPLETION_ACTIONS.get(event.type)
                if completed_action is not None:
                    for agent_id in event.agent_ids:
                        completed_actions_this_step[agent_id].add(completed_action)
                if event.type == EventType.FOOD_PURCHASED:
                    purchased_units += int(event.metadata["quantity"])
                    purchase_cost_cents += int(event.metadata["total_price_cents"])
                if event.type == EventType.FOOD_CONSUMED:
                    consumed_units += int(event.metadata["quantity"])
                if event.type == EventType.SALARY_RECEIVED and event.agent_ids:
                    salary_cents = int(event.metadata["salary_cents"])
                    salary_income_cents += salary_cents
                    salary_income_by_agent[event.agent_ids[0]] += salary_cents
                    salary_income_by_workplace[
                        str(event.metadata["workplace_id"])
                    ] += salary_cents
                    payment_key = (event.agent_ids[0], int(event.metadata["work_day"]))
                    if payment_key in paid_work_days:
                        duplicate_salary_payments += 1
                    paid_work_days.add(payment_key)
                if event.type in {
                    EventType.RECURRING_EXPENSE_PAID,
                    EventType.RECURRING_EXPENSE_MISSED,
                } and event.agent_ids:
                    agent_id = event.agent_ids[0]
                    expense_period = int(event.metadata["expense_period"])
                    expense_key = (agent_id, expense_period)
                    if expense_key in applied_expense_periods:
                        duplicate_recurring_expenses += 1
                    applied_expense_periods.add(expense_key)
                    if event.type == EventType.RECURRING_EXPENSE_PAID:
                        cost = int(event.metadata["total_cost_cents"])
                        recurring_expense_cents += cost
                        recurring_expense_by_agent[agent_id] += cost
                    else:
                        missed_expenses_by_agent[agent_id] += 1
                if event.type == EventType.HOME_CHANGED and event.agent_ids:
                    agent_id = event.agent_ids[0]
                    evaluation_period = int(event.metadata["evaluation_period"])
                    change_key = (agent_id, evaluation_period)
                    if change_key in applied_home_change_periods:
                        duplicate_home_changes += 1
                    applied_home_change_periods.add(change_key)
                    moving_cost = int(event.metadata["moving_cost_cents"])
                    moving_expense_cents += moving_cost
                    moving_expense_by_agent[agent_id] += moving_cost
                    home_changes_by_direction[str(event.metadata["direction"])] += 1
                    home_changes_by_agent[agent_id] += 1
                if event.type == EventType.WORK_FINISHED:
                    shifts_by_workplace[str(event.metadata["workplace_id"])] += 1
                if event.agent_ids and event.type in {
                    EventType.FOOD_PURCHASED,
                    EventType.EATING_FINISHED,
                    EventType.REST_FINISHED,
                    EventType.SLEEP_FINISHED,
                    EventType.WORK_FINISHED,
                    EventType.CONVERSATION_FINISHED,
                }:
                    completions_by_agent[event.agent_ids[0]][event.type.value] += 1
                if (
                    event.type == EventType.CONVERSATION_FINISHED
                    and len(event.agent_ids) == 2
                ):
                    first_id, second_id = sorted(event.agent_ids)
                    pair = f"{first_id}:{second_id}"
                    conversations_by_relationship_state[
                        str(
                            event.metadata.get(
                                "relationship_state_before",
                                RelationshipState.NEUTRAL.value,
                            )
                        )
                    ] += 1
                    conversation_pairs[pair] += 1
                    conversations_by_location[event.location_id or "outside"] += 1
                    conversations_by_agent[first_id] += 1
                    conversations_by_agent[second_id] += 1
                    partners_by_agent[first_id].add(second_id)
                    partners_by_agent[second_id].add(first_id)
                    for agent_id, conversation_partner_id in (
                        (first_id, second_id),
                        (second_id, first_id),
                    ):
                        dating_partner_id = active_dating_partner_by_agent.get(
                            agent_id
                        )
                        if dating_partner_id == conversation_partner_id:
                            dating_pair_conversations[agent_id] += 1
                        elif dating_partner_id is not None:
                            third_party_conversations_while_dating[agent_id] += 1
                    delta = float(event.metadata["affinity_delta"])
                    compatibility = float(event.metadata["compatibility"])
                    affinity_before = float(event.metadata["affinity_before"])
                    first = agents_by_id[first_id]
                    second = agents_by_id[second_id]
                    if first.workplace_id == second.workplace_id:
                        workplace_conversation_cohorts["same_workplace"] += 1
                        same_workplace_conversations[first.workplace_id] += 1
                        workplace_pairs[first.workplace_id].add(pair)
                    else:
                        workplace_conversation_cohorts["cross_workplace"] += 1
                        cross_workplace_conversations[first.workplace_id] += 1
                        cross_workplace_conversations[second.workplace_id] += 1
                    generosity_tone = (
                        (
                            first.personality.generosity
                            + second.personality.generosity
                        )
                        / 2
                        - 50
                    ) / 50
                    sociability_tone = (
                        (
                            first.personality.sociability
                            + second.personality.sociability
                        )
                        / 2
                        - 50
                    ) / 50
                    conversation_delta_signs[
                        "positive" if delta > 0 else "negative" if delta < 0 else "neutral"
                    ] += 1
                    social_component_totals["compatibility"] += compatibility * 2
                    social_component_totals["generosity"] += generosity_tone * 0.5
                    social_component_totals["sociability"] += sociability_tone * 0.3
                    social_component_totals["prior_affinity"] += (
                        affinity_before / 100 * 0.4
                    )
                    social_component_totals["mood"] += float(
                        event.metadata.get("mood_component", 0)
                    )
                    social_component_totals["observed_delta"] += delta
                if event.type in {
                    EventType.FRIENDSHIP_FORMED,
                    EventType.FRIENDSHIP_ENDED,
                    EventType.RIVALRY_FORMED,
                    EventType.RIVALRY_ENDED,
                }:
                    bond_transition_counts[event.type.value] += 1
                    bond_transition_records.append(
                        {
                            "type": event.type.value,
                            "pair": ":".join(sorted(event.agent_ids)),
                            "world_minutes": event.world_time.total_minutes,
                            "affinity": event.metadata["affinity"],
                            "interaction_count": event.metadata[
                                "interaction_count"
                            ],
                        }
                    )
                    relationship_age = event.metadata.get(
                        "relationship_age_minutes"
                    )
                    previous_state_duration = event.metadata.get(
                        "previous_state_duration_minutes"
                    )
                    if (
                        event.type == EventType.FRIENDSHIP_FORMED
                        and relationship_age is not None
                    ):
                        friendship_formation_ages.append(float(relationship_age))
                    if (
                        event.type == EventType.RIVALRY_FORMED
                        and relationship_age is not None
                    ):
                        rivalry_formation_ages.append(float(relationship_age))
                    if (
                        event.type == EventType.FRIENDSHIP_ENDED
                        and previous_state_duration is not None
                    ):
                        friendship_durations.append(float(previous_state_duration))
                    if (
                        event.type == EventType.RIVALRY_ENDED
                        and previous_state_duration is not None
                    ):
                        rivalry_durations.append(float(previous_state_duration))
                if event.type in {
                    EventType.ROMANTIC_INTEREST_FORMED,
                    EventType.ROMANTIC_INTEREST_ENDED,
                    EventType.MUTUAL_ROMANTIC_INTEREST_FORMED,
                    EventType.MUTUAL_ROMANTIC_INTEREST_ENDED,
                }:
                    romantic_transition_counts[event.type.value] += 1
                    interaction_id = str(event.metadata["interaction_id"])
                    if event.type in {
                        EventType.ROMANTIC_INTEREST_FORMED,
                        EventType.ROMANTIC_INTEREST_ENDED,
                    }:
                        source_id = str(event.metadata["source_agent_id"])
                        target_id = str(event.metadata["target_agent_id"])
                        transition_key = (
                            event.type.value,
                            source_id,
                            target_id,
                            interaction_id,
                        )
                        record: dict[str, object] = {
                            "type": event.type.value,
                            "direction": f"{source_id}:{target_id}",
                            "world_minutes": event.world_time.total_minutes,
                            "attraction": event.metadata["attraction_after"],
                            "compatibility": event.metadata["compatibility"],
                        }
                    else:
                        agent_a = str(event.metadata["agent_a_id"])
                        agent_b = str(event.metadata["agent_b_id"])
                        pair = tuple(sorted((agent_a, agent_b)))
                        transition_key = (
                            event.type.value,
                            pair[0],
                            pair[1],
                            interaction_id,
                        )
                        record = {
                            "type": event.type.value,
                            "pair": f"{pair[0]}:{pair[1]}",
                            "world_minutes": event.world_time.total_minutes,
                        }
                    if transition_key in seen_romantic_transition_keys:
                        duplicate_romantic_transition_events += 1
                    seen_romantic_transition_keys.add(transition_key)
                    romantic_transition_records.append(record)
                if event.type in {
                    EventType.ROMANTIC_RELATIONSHIP_STARTED,
                    EventType.ROMANTIC_RELATIONSHIP_ENDED,
                }:
                    romantic_relationship_transition_counts[event.type.value] += 1
                    agent_a = str(event.metadata["agent_a_id"])
                    agent_b = str(event.metadata["agent_b_id"])
                    pair = tuple(sorted((agent_a, agent_b)))
                    interaction_id = str(event.metadata["interaction_id"])
                    transition_key = (
                        event.type.value,
                        pair[0],
                        pair[1],
                        interaction_id,
                    )
                    if transition_key in seen_romantic_relationship_transition_keys:
                        duplicate_romantic_relationship_transition_events += 1
                    seen_romantic_relationship_transition_keys.add(transition_key)
                    record = {
                        "type": event.type.value,
                        "pair": f"{pair[0]}:{pair[1]}",
                        "world_minutes": event.world_time.total_minutes,
                        "attraction_a_to_b": event.metadata["attraction_a_to_b"],
                        "attraction_b_to_a": event.metadata["attraction_b_to_a"],
                        "affinity": event.metadata["affinity"],
                        "stability_after": event.metadata["stability_after"],
                        "quality_target": event.metadata["quality_target"],
                        "reason": event.metadata["reason"],
                    }
                    mutual_duration = event.metadata.get(
                        "mutual_interest_duration_minutes"
                    )
                    relationship_duration = event.metadata.get(
                        "relationship_duration_minutes"
                    )
                    if event.type == EventType.ROMANTIC_RELATIONSHIP_STARTED:
                        if mutual_duration is not None:
                            formation_mutual_interest_durations.append(
                                float(mutual_duration)
                            )
                        active_dating_partner_by_agent[agent_a] = agent_b
                        active_dating_partner_by_agent[agent_b] = agent_a
                    else:
                        if relationship_duration is not None:
                            ended_relationship_durations.append(
                                float(relationship_duration)
                            )
                        active_dating_partner_by_agent.pop(agent_a, None)
                        active_dating_partner_by_agent.pop(agent_b, None)
                    romantic_relationship_transition_records.append(record)
                if event.type == EventType.MOOD_CHANGED:
                    cause = str(event.metadata["cause"])
                    mood_event_causes[cause] += 1
                    mood_event_records.append(
                        {
                            "agent_id": event.metadata["agent_id"],
                            "agent_name": event.metadata["agent_name"],
                            "cause": cause,
                            "world_minutes": event.metadata["world_timestamp"],
                            "previous_mood": event.metadata["previous_mood"],
                            "applied_delta": event.metadata["applied_delta"],
                            "current_mood": event.metadata["current_mood"],
                        }
                    )
                if event.type in {
                    EventType.GOAL_STARTED,
                    EventType.GOAL_COMPLETED,
                    EventType.GOAL_ABANDONED,
                }:
                    goal_type = str(event.metadata["goal_type"])
                    record = {
                        "event": event.type.value,
                        "agent_id": event.agent_ids[0],
                        "goal_id": event.metadata["goal_id"],
                        "goal_type": goal_type,
                        "world_minutes": event.world_time.total_minutes,
                        "progress": event.metadata["progress"],
                        "target": event.metadata["target"],
                        "duration_minutes": event.metadata.get("duration_minutes"),
                        "end_reason": event.metadata.get("end_reason"),
                    }
                    goal_transitions.append(record)
                    goal_history_by_agent[event.agent_ids[0]].append(record)
                    if event.type == EventType.GOAL_STARTED:
                        goal_started_by_type[goal_type] += 1
                    else:
                        goal_id = str(event.metadata["goal_id"])
                        if goal_id in seen_goal_terminal_ids:
                            duplicate_goal_terminal_events += 1
                        seen_goal_terminal_ids.add(goal_id)
                        if event.type == EventType.GOAL_COMPLETED:
                            goal_completed_by_type[goal_type] += 1
                        else:
                            goal_abandoned_by_type[goal_type] += 1
                last_sequence = max(last_sequence, event.sequence)

            active_romantic_claims: set[str] = set()
            for relationship in snapshot.romantic_relationships:
                if not 0 <= relationship.stability <= 100:
                    invalid_romantic_relationship_observations += 1
                if relationship.state != RomanticRelationshipState.DATING:
                    continue
                participants = {relationship.agent_a, relationship.agent_b}
                if (
                    participants & active_romantic_claims
                    or relationship.started_at is None
                ):
                    invalid_romantic_relationship_observations += 1
                active_romantic_claims.update(participants)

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
                hunger_totals[agent.id] += agent.hunger
                energy_totals[agent.id] += agent.energy
                need_observations[agent.id] += 1
                mood_totals[agent.id] += agent.mood
                mood_observations[agent.id] += 1
                min_mood_by_agent[agent.id] = min(
                    min_mood_by_agent[agent.id], agent.mood
                )
                max_mood_by_agent[agent.id] = max(
                    max_mood_by_agent[agent.id], agent.mood
                )
                mood_band_counts[
                    "positive"
                    if agent.mood > 5
                    else "negative"
                    if agent.mood < -5
                    else "neutral"
                ] += 1
                extreme_started_at = extreme_mood_started_at[agent.id]
                if abs(agent.mood) >= 80:
                    if extreme_started_at is None:
                        extreme_mood_started_at[agent.id] = (
                            snapshot.time.total_minutes
                        )
                    else:
                        max_extreme_mood_duration = max(
                            max_extreme_mood_duration,
                            snapshot.time.total_minutes - extreme_started_at,
                        )
                elif extreme_started_at is not None:
                    max_extreme_mood_duration = max(
                        max_extreme_mood_duration,
                        snapshot.time.total_minutes - extreme_started_at,
                    )
                    extreme_mood_started_at[agent.id] = None
                min_hunger_by_agent[agent.id] = min(
                    min_hunger_by_agent[agent.id], agent.hunger
                )
                max_hunger_by_agent[agent.id] = max(
                    max_hunger_by_agent[agent.id], agent.hunger
                )
                min_energy_by_agent[agent.id] = min(
                    min_energy_by_agent[agent.id], agent.energy
                )
                max_energy_by_agent[agent.id] = max(
                    max_energy_by_agent[agent.id], agent.energy
                )
                minimum_money_cents = min(minimum_money_cents, agent.money_cents)
                maximum_money_cents = max(maximum_money_cents, agent.money_cents)
                minimum_reserve_days = min(
                    minimum_reserve_days, agent.financial_reserve_days
                )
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
                    or agent.workplace_id not in valid_workplace_ids
                    or agent.employment_version != 2
                    or not -100 <= agent.mood <= 100
                    or agent.mood_updated_at > snapshot.time.total_minutes
                    or agent.mood_version != 1
                    or agent.economy_version != 2
                    or agent.net_worth_cents != agent.money_cents
                    or agent.total_expense_cents
                    != agent.total_food_expense_cents
                    + agent.total_recurring_expense_cents
                    + agent.total_moving_expense_cents
                    or agent.housing_cost_cents
                    != HOUSING_PROFILES[agent.home_id].cost_cents
                    or agent.housing_comfort
                    != HOUSING_PROFILES[agent.home_id].comfort
                ):
                    invalid_state_observations += 1
                goal = agent.personal_goal
                if goal is not None and (
                    goal.progress < 0
                    or goal.progress > goal.target
                    or (
                        goal.status == PersonalGoalStatus.ACTIVE
                        and goal.ended_at is not None
                    )
                    or (
                        goal.status != PersonalGoalStatus.ACTIVE
                        and (goal.ended_at is None or goal.end_reason is None)
                    )
                    or goal.version != 1
                ):
                    invalid_goal_observations += 1

                previous_action = previous_actions[agent.id]
                if previous_action != agent.current_action:
                    action_switches[agent.id] += 1
                    if (
                        previous_action != ActionType.WANDER
                        and agent.current_action != ActionType.WANDER
                        and previous_action
                        not in completed_actions_this_step[agent.id]
                    ):
                        committed_action_interruptions += 1
                        if previous_action == ActionType.SOCIALIZE:
                            social_action_interruptions += 1
                        interruption_transitions[
                            f"{previous_action.value}->{agent.current_action.value}"
                        ] += 1
                    previous_actions[agent.id] = agent.current_action
                if agent.current_action != ActionType.WANDER:
                    max_timed_action_age = max(
                        max_timed_action_age,
                        snapshot.time.total_minutes - agent.action_started_at,
                    )
                if agent.current_action == ActionType.SOCIALIZE:
                    max_social_action_age = max(
                        max_social_action_age,
                        snapshot.time.total_minutes - agent.action_started_at,
                    )
                    if (
                        agent.social_partner_id is None
                        or agent.social_interaction_id is None
                    ):
                        invalid_social_observations += 1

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
                    available_candidates = [
                        candidate
                        for candidate in evaluation.actions
                        if candidate.available and candidate.score is not None
                    ]
                    counterfactual = available_candidates[0]
                    counterfactual_score = (
                        counterfactual.score - counterfactual.mood_adjustment
                    )
                    for candidate in available_candidates[1:]:
                        score_without_mood = (
                            candidate.score - candidate.mood_adjustment
                        )
                        if score_without_mood > counterfactual_score:
                            counterfactual = candidate
                            counterfactual_score = score_without_mood
                    if counterfactual.action != evaluation.chosen_action:
                        mood_changed_choices[evaluation.chosen_action.value] += 1
                    goal_counterfactual = available_candidates[0]
                    goal_counterfactual_score = (
                        goal_counterfactual.score
                        - goal_counterfactual.goal_adjustment
                    )
                    for candidate in available_candidates[1:]:
                        score_without_goal = (
                            candidate.score - candidate.goal_adjustment
                        )
                        if score_without_goal > goal_counterfactual_score:
                            goal_counterfactual = candidate
                            goal_counterfactual_score = score_without_goal
                    if goal_counterfactual.action != evaluation.chosen_action:
                        goal_changed_choices[evaluation.chosen_action.value] += 1
                    for candidate in evaluation.actions:
                        if candidate.available:
                            if candidate.base_score is None or candidate.score is None:
                                invalid_decision_observations += 1
                            else:
                                decision_score_totals[candidate.action.value] += candidate.score
                                decision_score_counts[candidate.action.value] += 1
                                modifier_sum = sum(
                                    modifier.effect
                                    for modifier in candidate.personality_modifiers
                                )
                                expected_score = max(
                                    0.0,
                                    min(
                                        1.0,
                                        candidate.base_score
                                        + candidate.personality_adjustment
                                        + candidate.mood_adjustment
                                        + candidate.goal_adjustment,
                                    ),
                                )
                                if (
                                    abs(modifier_sum - candidate.personality_adjustment)
                                    > 1e-9
                                    or abs(expected_score - candidate.score) > 1e-9
                                ):
                                    invalid_decision_observations += 1
                                for modifier in candidate.personality_modifiers:
                                    personality_modifier_counts[modifier.trait.value] += 1
                                mood_adjustment_totals[candidate.action.value] += (
                                    candidate.mood_adjustment
                                )
                                mood_adjustment_counts[candidate.action.value] += 1
                                mood_adjustment_signs[candidate.action.value][
                                    "positive"
                                    if candidate.mood_adjustment > 0
                                    else "negative"
                                    if candidate.mood_adjustment < 0
                                    else "zero"
                                ] += 1
                                goal_adjustment_totals[candidate.action.value] += (
                                    candidate.goal_adjustment
                                )
                                goal_adjustment_counts[candidate.action.value] += 1
                                goal_adjustment_signs[candidate.action.value][
                                    "positive"
                                    if candidate.goal_adjustment > 0
                                    else "negative"
                                    if candidate.goal_adjustment < 0
                                    else "zero"
                                ] += 1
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
                    elif selected.base_score is not None and selected.score is not None:
                        chosen_base_score_totals[agent.id] += selected.base_score
                        chosen_final_score_totals[agent.id] += selected.score
                        chosen_adjustment_totals[agent.id] += (
                            selected.personality_adjustment
                        )
                        chosen_adjustment_absolute_totals[agent.id] += abs(
                            selected.personality_adjustment
                        )
                        chosen_mood_adjustment_totals[agent.id] += (
                            selected.mood_adjustment
                        )
                        chosen_goal_adjustment_totals[agent.id] += (
                            selected.goal_adjustment
                        )

            if (step_index + 1) % (24 * 12) == 0:
                for agent in snapshot.agents:
                    mood_daily_trajectories[agent.id].append(round(agent.mood, 2))
                    economy_daily_trajectories[agent.id].append(
                        {
                            "balance_cents": agent.money_cents,
                            "income_cents": agent.total_income_cents,
                            "expense_cents": agent.total_expense_cents,
                            "reserve_days": agent.financial_reserve_days,
                            "net_worth_cents": agent.net_worth_cents,
                            "housing_cost_cents": agent.housing_cost_cents,
                            "housing_comfort": agent.housing_comfort,
                            "home_change_count": agent.home_change_count,
                        }
                    )
                for interest in snapshot.romantic_interests:
                    romantic_daily_trajectories[
                        f"{interest.source_agent_id}:{interest.target_agent_id}"
                    ].append(
                        {
                            "day": (step_index + 1) // (24 * 12),
                            "attraction": interest.attraction,
                            "state": interest.state.value,
                        }
                    )
                for relationship in snapshot.romantic_relationships:
                    if relationship.relationship_count == 0:
                        continue
                    romantic_relationship_daily_trajectories[
                        f"{relationship.agent_a}:{relationship.agent_b}"
                    ].append(
                        {
                            "day": (step_index + 1) // (24 * 12),
                            "state": relationship.state.value,
                            "stability": relationship.stability,
                            "quality_target": relationship.last_quality_target,
                        }
                    )

        for _agent_id, extreme_started_at in extreme_mood_started_at.items():
            if extreme_started_at is not None:
                max_extreme_mood_duration = max(
                    max_extreme_mood_duration,
                    engine.clock.total_minutes - extreme_started_at,
                )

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
        per_agent_metrics = {
            agent_id: {
                "personality": agents_by_id[agent_id].personality.model_dump(),
                "employment": {
                    "profession": agents_by_id[agent_id].profession,
                    "workplace_id": agents_by_id[agent_id].workplace_id,
                    "work_start_minute": agents_by_id[agent_id].work_start_minute,
                    "work_end_minute": agents_by_id[agent_id].work_end_minute,
                    "salary_cents": agents_by_id[agent_id].salary_cents,
                    "salary_received_cents": salary_income_by_agent[agent_id],
                },
                "choices": dict(sorted(decisions_by_agent[agent_id].items())),
                "choice_entropy": normalized_entropy(decisions_by_agent[agent_id]),
                "decision_changes": decision_changes[agent_id],
                "completed_work_shifts": completions_by_agent[agent_id][
                    EventType.WORK_FINISHED.value
                ],
                "completed_food_purchases": completions_by_agent[agent_id][
                    EventType.FOOD_PURCHASED.value
                ],
                "completed_conversations": conversations_by_agent[agent_id],
                "distinct_social_partners": len(partners_by_agent[agent_id]),
                "average_chosen_base_score": round(
                    chosen_base_score_totals[agent_id]
                    / sum(decisions_by_agent[agent_id].values()),
                    4,
                ),
                "average_chosen_final_score": round(
                    chosen_final_score_totals[agent_id]
                    / sum(decisions_by_agent[agent_id].values()),
                    4,
                ),
                "average_personality_adjustment": round(
                    chosen_adjustment_totals[agent_id]
                    / sum(decisions_by_agent[agent_id].values()),
                    5,
                ),
                "average_absolute_personality_adjustment": round(
                    chosen_adjustment_absolute_totals[agent_id]
                    / sum(decisions_by_agent[agent_id].values()),
                    5,
                ),
                "mood": {
                    "average": round(
                        mood_totals[agent_id] / mood_observations[agent_id], 2
                    ),
                    "range": [
                        round(min_mood_by_agent[agent_id], 2),
                        round(max_mood_by_agent[agent_id], 2),
                    ],
                    "final": round(agents_by_id[agent_id].mood, 2),
                    "average_chosen_adjustment": round(
                        chosen_mood_adjustment_totals[agent_id]
                        / sum(decisions_by_agent[agent_id].values()),
                        5,
                    ),
                },
                "goal": {
                    "current": (
                        agents_by_id[agent_id].personal_goal.model_dump(mode="json")
                        if agents_by_id[agent_id].personal_goal is not None
                        else None
                    ),
                    "history": goal_history_by_agent[agent_id],
                    "average_chosen_adjustment": round(
                        chosen_goal_adjustment_totals[agent_id]
                        / sum(decisions_by_agent[agent_id].values()),
                        5,
                    ),
                },
                "needs": {
                    "average_hunger": round(
                        hunger_totals[agent_id] / need_observations[agent_id], 2
                    ),
                    "hunger_range": [
                        round(min_hunger_by_agent[agent_id], 2),
                        round(max_hunger_by_agent[agent_id], 2),
                    ],
                    "average_energy": round(
                        energy_totals[agent_id] / need_observations[agent_id], 2
                    ),
                    "energy_range": [
                        round(min_energy_by_agent[agent_id], 2),
                        round(max_energy_by_agent[agent_id], 2),
                    ],
                },
                "final_money_cents": agents_by_id[agent_id].money_cents,
                "economy": {
                    "home_id": agents_by_id[agent_id].home_id,
                    "housing_cost_cents": agents_by_id[agent_id].housing_cost_cents,
                    "housing_comfort": agents_by_id[agent_id].housing_comfort,
                    "recurring_expense_cents": (
                        agents_by_id[agent_id].recurring_expense_cents
                    ),
                    "income_cents": agents_by_id[agent_id].total_income_cents,
                    "food_expense_cents": (
                        agents_by_id[agent_id].total_food_expense_cents
                    ),
                    "recurring_expense_paid_cents": (
                        agents_by_id[agent_id].total_recurring_expense_cents
                    ),
                    "moving_expense_cents": (
                        agents_by_id[agent_id].total_moving_expense_cents
                    ),
                    "total_expense_cents": (
                        agents_by_id[agent_id].total_expense_cents
                    ),
                    "balance_cents": agents_by_id[agent_id].money_cents,
                    "reserve_days": agents_by_id[agent_id].financial_reserve_days,
                    "net_worth_cents": agents_by_id[agent_id].net_worth_cents,
                    "missed_expenses": (
                        agents_by_id[agent_id].missed_recurring_expense_count
                    ),
                    "home_change_count": agents_by_id[agent_id].home_change_count,
                    "last_home_change": (
                        agents_by_id[agent_id].last_home_change.model_dump(
                            mode="json"
                        )
                        if agents_by_id[agent_id].last_home_change is not None
                        else None
                    ),
                },
                "final_food_units": agents_by_id[agent_id].food_units,
            }
            for agent_id in sorted(agents_by_id)
        }
        work_attendance = [
            (
                float(agents_by_id[agent_id].personality.responsibility),
                float(completions_by_agent[agent_id][EventType.WORK_FINISHED.value]),
            )
            for agent_id in sorted(agents_by_id)
        ]
        ambition_attendance = [
            (
                float(agents_by_id[agent_id].personality.ambition),
                float(completions_by_agent[agent_id][EventType.WORK_FINISHED.value]),
            )
            for agent_id in sorted(agents_by_id)
        ]
        impulsivity_changes = [
            (
                float(agents_by_id[agent_id].personality.impulsivity),
                decision_changes[agent_id]
                / sum(decisions_by_agent[agent_id].values())
                * 1_000,
            )
            for agent_id in sorted(agents_by_id)
        ]
        impulsivity_variety = [
            (
                float(agents_by_id[agent_id].personality.impulsivity),
                normalized_entropy(decisions_by_agent[agent_id]),
            )
            for agent_id in sorted(agents_by_id)
        ]
        sociability_conversations = [
            (
                float(agents_by_id[agent_id].personality.sociability),
                float(conversations_by_agent[agent_id]),
            )
            for agent_id in sorted(agents_by_id)
        ]
        final_relationships = list(engine.social_system.relationships.values())
        final_romantic_interests = engine.romantic_system.snapshots()
        final_romantic_relationships = (
            engine.romantic_relationship_system.snapshots()
        )
        attraction_values = [
            interest.attraction for interest in final_romantic_interests
        ]
        interested_directions = {
            (interest.source_agent_id, interest.target_agent_id)
            for interest in final_romantic_interests
            if interest.state == RomanticInterestState.INTERESTED
        }
        mutual_interest_pairs = {
            tuple(sorted((source_id, target_id)))
            for source_id, target_id in interested_directions
            if (target_id, source_id) in interested_directions
        }
        unilateral_directions = {
            direction
            for direction in interested_directions
            if (direction[1], direction[0]) not in interested_directions
        }
        active_romantic_relationships = [
            relationship
            for relationship in final_romantic_relationships
            if relationship.state == RomanticRelationshipState.DATING
        ]
        ever_romantic_pairs = {
            (relationship.agent_a, relationship.agent_b)
            for relationship in final_romantic_relationships
            if relationship.relationship_count > 0
        }
        mutual_without_relationship = mutual_interest_pairs - ever_romantic_pairs
        active_romantic_agents = {
            agent_id
            for relationship in active_romantic_relationships
            for agent_id in (relationship.agent_a, relationship.agent_b)
        }
        agents_without_active_relationship = [
            agent.id
            for agent in engine.agents
            if agent.id not in active_romantic_agents
        ]
        agents_never_in_relationship = [
            agent.id
            for agent in engine.agents
            if not any(
                agent.id in pair
                for pair in ever_romantic_pairs
            )
        ]
        incoming_interest_by_agent = Counter(
            target_id for _, target_id in interested_directions
        )
        agents_without_interest = [
            agent.id
            for agent in engine.agents
            if not any(
                source_id == agent.id
                for source_id, _ in interested_directions
            )
        ]
        ranked_attractions = sorted(
            (
                {
                    "direction": (
                        f"{interest.source_agent_id}:{interest.target_agent_id}"
                    ),
                    "attraction": interest.attraction,
                    "state": interest.state.value,
                    "compatibility": interest.last_compatibility,
                    "interactions": interest.interaction_count,
                }
                for interest in final_romantic_interests
            ),
            key=lambda item: (
                -float(item["attraction"]),
                str(item["direction"]),
            ),
        )
        affinity_values = [relationship.affinity for relationship in final_relationships]
        ordered_affinities = sorted(affinity_values)
        total_conversations = sum(conversation_pairs.values())
        busiest_pair_share = (
            max(conversation_pairs.values()) / total_conversations
            if total_conversations
            else 0.0
        )
        top_five_conversation_share = (
            sum(sorted(conversation_pairs.values(), reverse=True)[:5])
            / total_conversations
            if total_conversations
            else 0.0
        )
        relationship_state_counts = Counter(
            relationship.state.value for relationship in final_relationships
        )
        bonds_by_agent = {
            agent.id: {
                RelationshipState.FRIEND.value: sum(
                    relationship.state == RelationshipState.FRIEND
                    and agent.id in {relationship.agent_a, relationship.agent_b}
                    for relationship in final_relationships
                ),
                RelationshipState.RIVAL.value: sum(
                    relationship.state == RelationshipState.RIVAL
                    and agent.id in {relationship.agent_a, relationship.agent_b}
                    for relationship in final_relationships
                ),
            }
            for agent in engine.agents
        }
        active_bond_ages = {
            state.value: [
                engine.clock.total_minutes - relationship.state_changed_at
                for relationship in final_relationships
                if relationship.state == state
                and relationship.state_changed_at is not None
            ]
            for state in (RelationshipState.FRIEND, RelationshipState.RIVAL)
        }
        active_bonds = [
            {
                "pair": f"{relationship.agent_a}:{relationship.agent_b}",
                "state": relationship.state.value,
                "affinity": relationship.affinity,
                "interaction_count": relationship.interaction_count,
                "formed_at_minutes": relationship.state_changed_at,
                "active_duration_minutes": round(
                    engine.clock.total_minutes - relationship.state_changed_at,
                    2,
                ),
            }
            for relationship in sorted(
                final_relationships,
                key=lambda item: (item.agent_a, item.agent_b),
            )
            if relationship.state != RelationshipState.NEUTRAL
            and relationship.state_changed_at is not None
        ]
        locations_by_id = {location.id: location for location in engine.locations}
        workplace_ids = sorted({agent.workplace_id for agent in engine.agents})
        workplace_metrics = {
            workplace_id: {
                "name": locations_by_id[workplace_id].name,
                "staff": sorted(
                    agent.id
                    for agent in engine.agents
                    if agent.workplace_id == workplace_id
                ),
                "professions": sorted(
                    {
                        agent.profession
                        for agent in engine.agents
                        if agent.workplace_id == workplace_id
                    }
                ),
                "completed_work_shifts": shifts_by_workplace[workplace_id],
                "salary_income_cents": salary_income_by_workplace[workplace_id],
                "completed_food_purchases": sum(
                    completions_by_agent[agent.id][EventType.FOOD_PURCHASED.value]
                    for agent in engine.agents
                    if agent.workplace_id == workplace_id
                ),
                "conversations_at_location": conversations_by_location[workplace_id],
                "same_workplace_conversations": same_workplace_conversations[
                    workplace_id
                ],
                "same_workplace_pairs": len(workplace_pairs[workplace_id]),
                "cross_workplace_conversation_participations": (
                    cross_workplace_conversations[workplace_id]
                ),
            }
            for workplace_id in workplace_ids
        }
        ranked_pairs = sorted(
            conversation_pairs.items(), key=lambda item: (-item[1], item[0])
        )
        rare_pairs = sorted(
            conversation_pairs.items(), key=lambda item: (item[1], item[0])
        )[:5]
        goal_duration_minutes: dict[str, list[float]] = defaultdict(list)
        for transition in goal_transitions:
            if transition["event"] == EventType.GOAL_STARTED.value:
                continue
            duration = transition.get("duration_minutes")
            if isinstance(duration, (int, float)):
                goal_duration_minutes[str(transition["goal_type"])].append(
                    float(duration)
                )
        final_goal_status_counts = Counter(
            agent.personal_goal.status.value
            if agent.personal_goal is not None
            else "NONE"
            for agent in engine.agents
        )
        summary: dict[str, object] = {
            "simulated_days": days,
            "seed": seed,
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
                "personality_modifier_counts": dict(
                    sorted(personality_modifier_counts.items())
                ),
                "per_agent_metrics": per_agent_metrics,
                "personality_correlations": {
                    "responsibility_vs_completed_work_shifts": pearson(
                        work_attendance
                    ),
                    "ambition_vs_completed_work_shifts": pearson(
                        ambition_attendance
                    ),
                    "impulsivity_vs_decision_changes_per_1000": pearson(
                        impulsivity_changes
                    ),
                    "impulsivity_vs_choice_entropy": pearson(
                        impulsivity_variety
                    ),
                    "sociability_vs_completed_conversations": pearson(
                        sociability_conversations
                    ),
                },
            },
            "mood": {
                "average": round(
                    sum(mood_totals.values()) / sum(mood_observations.values()),
                    2,
                ),
                "range": [
                    round(min(min_mood_by_agent.values()), 2),
                    round(max(max_mood_by_agent.values()), 2),
                ],
                "final_range": [
                    round(min(agent.mood for agent in engine.agents), 2),
                    round(max(agent.mood for agent in engine.agents), 2),
                ],
                "time_band_observations": {
                    band: mood_band_counts[band]
                    for band in ("positive", "neutral", "negative")
                },
                "time_band_shares": {
                    band: round(
                        mood_band_counts[band] / sum(mood_band_counts.values()),
                        4,
                    )
                    for band in ("positive", "neutral", "negative")
                },
                "event_causes": dict(sorted(mood_event_causes.items())),
                "largest_changes": sorted(
                    mood_event_records,
                    key=lambda item: (
                        -abs(float(item["applied_delta"])),
                        float(item["world_minutes"]),
                    ),
                )[:10],
                "daily_trajectories": {
                    agent_id: values
                    for agent_id, values in sorted(mood_daily_trajectories.items())
                },
                "average_utility_adjustment_by_action": {
                    action: round(
                        mood_adjustment_totals[action]
                        / mood_adjustment_counts[action],
                        5,
                    )
                    for action in sorted(mood_adjustment_counts)
                },
                "utility_adjustment_signs_by_action": {
                    action: dict(sorted(counts.items()))
                    for action, counts in sorted(mood_adjustment_signs.items())
                },
                "changed_choice_count": sum(mood_changed_choices.values()),
                "changed_choices": dict(sorted(mood_changed_choices.items())),
                "socialize_effect": {
                    "average_adjustment": round(
                        mood_adjustment_totals[ActionType.SOCIALIZE.value]
                        / max(
                            1,
                            mood_adjustment_counts[ActionType.SOCIALIZE.value],
                        ),
                        5,
                    ),
                    "signs": dict(
                        sorted(
                            mood_adjustment_signs[
                                ActionType.SOCIALIZE.value
                            ].items()
                        )
                    ),
                    "promoted_to_chosen": mood_changed_choices[
                        ActionType.SOCIALIZE.value
                    ],
                },
                "max_continuous_extreme_duration_minutes": round(
                    max_extreme_mood_duration, 2
                ),
            },
            "goals": {
                "started_by_type": dict(sorted(goal_started_by_type.items())),
                "completed_by_type": dict(sorted(goal_completed_by_type.items())),
                "abandoned_by_type": dict(sorted(goal_abandoned_by_type.items())),
                "distinct_types_started": len(goal_started_by_type),
                "final_status_counts": dict(sorted(final_goal_status_counts.items())),
                "duration_minutes_by_type": {
                    goal_type: {
                        "count": len(values),
                        "average": round(sum(values) / len(values), 2),
                        "range": [round(min(values), 2), round(max(values), 2)],
                    }
                    for goal_type, values in sorted(goal_duration_minutes.items())
                },
                "transition_records": goal_transitions,
                "per_agent_history": {
                    agent_id: values
                    for agent_id, values in sorted(goal_history_by_agent.items())
                },
                "final_by_agent": {
                    agent.id: (
                        agent.personal_goal.model_dump(mode="json")
                        if agent.personal_goal is not None
                        else None
                    )
                    for agent in sorted(engine.agents, key=lambda item: item.id)
                },
                "average_utility_adjustment_by_action": {
                    action: round(
                        goal_adjustment_totals[action]
                        / goal_adjustment_counts[action],
                        5,
                    )
                    for action in sorted(goal_adjustment_counts)
                },
                "utility_adjustment_signs_by_action": {
                    action: dict(sorted(counts.items()))
                    for action, counts in sorted(goal_adjustment_signs.items())
                },
                "changed_choice_count": sum(goal_changed_choices.values()),
                "changed_choices": dict(sorted(goal_changed_choices.items())),
                "duplicate_terminal_events": duplicate_goal_terminal_events,
                "invalid_observations": invalid_goal_observations,
            },
            "social": {
                "completed_conversations": total_conversations,
                "conversations_by_pair": dict(sorted(conversation_pairs.items())),
                "conversations_by_agent": dict(sorted(conversations_by_agent.items())),
                "conversations_by_location": dict(
                    sorted(conversations_by_location.items())
                ),
                "workplace_cohorts": {
                    "same_workplace_conversations": workplace_conversation_cohorts[
                        "same_workplace"
                    ],
                    "cross_workplace_conversations": workplace_conversation_cohorts[
                        "cross_workplace"
                    ],
                },
                "frequent_pairs": dict(ranked_pairs[:5]),
                "rare_pairs": dict(rare_pairs),
                "distinct_partners_by_agent": {
                    agent_id: len(partners_by_agent[agent_id])
                    for agent_id in sorted(agents_by_id)
                },
                "relationship_count": len(final_relationships),
                "affinity_by_pair": {
                    f"{relationship.agent_a}:{relationship.agent_b}": relationship.affinity
                    for relationship in sorted(
                        final_relationships,
                        key=lambda item: (item.agent_a, item.agent_b),
                    )
                },
                "affinity_values": ordered_affinities,
                "affinity_range": [
                    round(min(affinity_values), 2) if affinity_values else 0.0,
                    round(max(affinity_values), 2) if affinity_values else 0.0,
                ],
                "average_affinity": round(
                    sum(affinity_values) / len(affinity_values), 2
                ) if affinity_values else 0.0,
                "positive_relationships": sum(value > 0 for value in affinity_values),
                "neutral_relationships": sum(value == 0 for value in affinity_values),
                "negative_relationships": sum(value < 0 for value in affinity_values),
                "busiest_pair_share": round(busiest_pair_share, 4),
                "top_five_pair_share": round(top_five_conversation_share, 4),
                "conversation_count_range": [
                    min(conversation_pairs.values()) if conversation_pairs else 0,
                    max(conversation_pairs.values()) if conversation_pairs else 0,
                ],
                "conversation_delta_signs": dict(
                    sorted(conversation_delta_signs.items())
                ),
                "conversations_by_relationship_state_before": dict(
                    sorted(conversations_by_relationship_state.items())
                ),
                "formal_relationships": {
                    "final_state_counts": {
                        state.value: relationship_state_counts[state.value]
                        for state in RelationshipState
                    },
                    "transitions": dict(sorted(bond_transition_counts.items())),
                    "transition_records": bond_transition_records,
                    "active_bonds": active_bonds,
                    "bonds_by_agent": bonds_by_agent,
                    "friendship_formation_age_minutes": [
                        round(value, 2) for value in friendship_formation_ages
                    ],
                    "rivalry_formation_age_minutes": [
                        round(value, 2) for value in rivalry_formation_ages
                    ],
                    "ended_friendship_duration_minutes": [
                        round(value, 2) for value in friendship_durations
                    ],
                    "ended_rivalry_duration_minutes": [
                        round(value, 2) for value in rivalry_durations
                    ],
                    "longest_active_friendship_minutes": round(
                        max(active_bond_ages[RelationshipState.FRIEND.value], default=0),
                        2,
                    ),
                    "longest_active_rivalry_minutes": round(
                        max(active_bond_ages[RelationshipState.RIVAL.value], default=0),
                        2,
                    ),
                },
                "mean_outcome_components": {
                    name: round(total / total_conversations, 4)
                    for name, total in sorted(social_component_totals.items())
                } if total_conversations else {},
                "active_interactions_at_end": len(
                    engine.social_system.active_interactions
                ),
                "max_social_action_age_minutes": round(max_social_action_age, 2),
                "social_action_interruptions": social_action_interruptions,
                "invalid_social_observations": invalid_social_observations,
            },
            "romance": {
                "transitions": dict(sorted(romantic_transition_counts.items())),
                "transition_records": romantic_transition_records,
                "directional_records": len(final_romantic_interests),
                "interested_directions": len(interested_directions),
                "unilateral_interests": len(unilateral_directions),
                "unilateral_directions": [
                    f"{source_id}:{target_id}"
                    for source_id, target_id in sorted(unilateral_directions)
                ],
                "mutual_interest_pairs": len(mutual_interest_pairs),
                "mutual_pairs": [
                    f"{pair[0]}:{pair[1]}"
                    for pair in sorted(mutual_interest_pairs)
                ],
                "agents_without_interest": agents_without_interest,
                "average_attraction": round(
                    sum(attraction_values) / len(attraction_values), 2
                ) if attraction_values else 0.0,
                "maximum_attraction": round(max(attraction_values), 2)
                if attraction_values else 0.0,
                "top_directional_attractions": ranked_attractions[:10],
                "incoming_interest_by_agent": dict(
                    sorted(incoming_interest_by_agent.items())
                ),
                "duplicate_transition_events": (
                    duplicate_romantic_transition_events
                ),
                "formal_relationships": {
                    "transitions": dict(
                        sorted(romantic_relationship_transition_counts.items())
                    ),
                    "transition_records": (
                        romantic_relationship_transition_records
                    ),
                    "active_at_end": len(active_romantic_relationships),
                    "active_pairs": [
                        f"{relationship.agent_a}:{relationship.agent_b}"
                        for relationship in active_romantic_relationships
                    ],
                    "active_details": [
                        {
                            "pair": (
                                f"{relationship.agent_a}:{relationship.agent_b}"
                            ),
                            "stability": relationship.stability,
                            "quality_target": relationship.last_quality_target,
                            "started_at": relationship.started_at,
                            "active_duration_minutes": (
                                round(
                                    engine.clock.total_minutes
                                    - relationship.started_at,
                                    2,
                                )
                                if relationship.started_at is not None
                                else None
                            ),
                        }
                        for relationship in active_romantic_relationships
                    ],
                    "started": romantic_relationship_transition_counts[
                        EventType.ROMANTIC_RELATIONSHIP_STARTED.value
                    ],
                    "ended": romantic_relationship_transition_counts[
                        EventType.ROMANTIC_RELATIONSHIP_ENDED.value
                    ],
                    "average_mutual_interest_minutes_before_formation": (
                        round(
                            sum(formation_mutual_interest_durations)
                            / len(formation_mutual_interest_durations),
                            2,
                        )
                        if formation_mutual_interest_durations
                        else None
                    ),
                    "ended_durations_minutes": [
                        round(value, 2)
                        for value in ended_relationship_durations
                    ],
                    "average_ended_duration_minutes": (
                        round(
                            sum(ended_relationship_durations)
                            / len(ended_relationship_durations),
                            2,
                        )
                        if ended_relationship_durations
                        else None
                    ),
                    "mutual_interests_never_formalized": len(
                        mutual_without_relationship
                    ),
                    "mutual_pairs_never_formalized": [
                        f"{pair[0]}:{pair[1]}"
                        for pair in sorted(mutual_without_relationship)
                    ],
                    "agents_without_active_relationship": (
                        agents_without_active_relationship
                    ),
                    "agents_never_in_relationship": agents_never_in_relationship,
                    "dating_pair_conversations_by_agent": dict(
                        sorted(dating_pair_conversations.items())
                    ),
                    "third_party_conversations_while_dating": dict(
                        sorted(third_party_conversations_while_dating.items())
                    ),
                    "partners_with_third_party_conversations": sorted(
                        agent_id
                        for agent_id, count in (
                            third_party_conversations_while_dating.items()
                        )
                        if count > 0
                    ),
                    "duplicate_transition_events": (
                        duplicate_romantic_relationship_transition_events
                    ),
                    "invalid_observations": (
                        invalid_romantic_relationship_observations
                    ),
                    "daily_trajectories": dict(
                        sorted(
                            romantic_relationship_daily_trajectories.items()
                        )
                    ),
                },
                "daily_trajectories": dict(
                    sorted(romantic_daily_trajectories.items())
                ),
            },
            "behavior": {
                "action_time_minutes": dict(sorted(action_time_minutes.items())),
                "max_action_switches_per_agent": max(action_switches.values()),
                "committed_action_interruptions": committed_action_interruptions,
                "max_timed_action_age_minutes": round(max_timed_action_age, 2),
                "agents_without_core_completion": [
                    agent.id
                    for agent in engine.agents
                    if (
                        any(
                            completions_by_agent[agent.id][event_type.value] == 0
                            for event_type in (
                                EventType.EATING_FINISHED,
                                EventType.SLEEP_FINISHED,
                                EventType.WORK_FINISHED,
                            )
                        )
                        or conversations_by_agent[agent.id] == 0
                    )
                ],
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
                "recurring_expense_cents": recurring_expense_cents,
                "moving_expense_cents": moving_expense_cents,
                "recurring_expense_payments": event_counts[
                    EventType.RECURRING_EXPENSE_PAID.value
                ],
                "recurring_expense_misses": event_counts[
                    EventType.RECURRING_EXPENSE_MISSED.value
                ],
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
                "duplicate_recurring_expenses": duplicate_recurring_expenses,
                "duplicate_home_changes": duplicate_home_changes,
                "invalid_state_observations": invalid_state_observations,
            },
            "economy": {
                "average_income_cents": round(
                    sum(agent.total_income_cents for agent in engine.agents)
                    / len(engine.agents),
                    2,
                ),
                "average_expense_cents": round(
                    sum(agent.total_expense_cents for agent in engine.agents)
                    / len(engine.agents),
                    2,
                ),
                "average_balance_cents": round(
                    sum(agent.money_cents for agent in engine.agents)
                    / len(engine.agents),
                    2,
                ),
                "average_reserve_days": round(
                    sum(agent.financial_reserve_days for agent in engine.agents)
                    / len(engine.agents),
                    2,
                ),
                "minimum_reserve_days": round(minimum_reserve_days, 2),
                "average_net_worth_cents": round(
                    sum(agent.net_worth_cents for agent in engine.agents)
                    / len(engine.agents),
                    2,
                ),
                "balance_range_cents": [
                    min(agent.money_cents for agent in engine.agents),
                    max(agent.money_cents for agent in engine.agents),
                ],
                "balance_dispersion_cents": round(
                    pstdev(agent.money_cents for agent in engine.agents), 2
                ),
                "average_housing_cost_cents": round(
                    sum(agent.housing_cost_cents for agent in engine.agents)
                    / len(engine.agents),
                    2,
                ),
                "average_housing_comfort": round(
                    sum(agent.housing_comfort for agent in engine.agents)
                    / len(engine.agents),
                    2,
                ),
                "home_changes": dict(sorted(home_changes_by_direction.items())),
                "home_changes_by_agent": dict(sorted(home_changes_by_agent.items())),
                "agents_never_moved": sorted(
                    agent.id
                    for agent in engine.agents
                    if home_changes_by_agent[agent.id] == 0
                ),
                "final_home_distribution": dict(
                    sorted(Counter(agent.home_id for agent in engine.agents).items())
                ),
                "initial_home_by_agent": dict(sorted(initial_home_by_agent.items())),
                "paid_by_agent": dict(sorted(recurring_expense_by_agent.items())),
                "moving_paid_by_agent": dict(
                    sorted(moving_expense_by_agent.items())
                ),
                "missed_by_agent": dict(sorted(missed_expenses_by_agent.items())),
                "daily_trajectories": dict(
                    sorted(economy_daily_trajectories.items())
                ),
            },
            "workplaces": workplace_metrics,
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
        if total_conversations == 0:
            raise RuntimeError("no social conversation was completed")
        if any(conversations_by_agent[agent.id] == 0 for agent in engine.agents):
            raise RuntimeError("not every agent completed a social conversation")
        if invalid_social_observations:
            raise RuntimeError("an inconsistent social reservation was observed")
        if any(
            relationship.state != RelationshipState.NEUTRAL
            and (
                relationship.state_changed_at is None
                or relationship.last_state_change_interaction_id is None
            )
            for relationship in final_relationships
        ):
            raise RuntimeError("a formal relationship is missing transition state")
        if duplicate_romantic_transition_events:
            raise RuntimeError("a romantic transition event was emitted more than once")
        if duplicate_romantic_relationship_transition_events:
            raise RuntimeError(
                "a formal romantic transition event was emitted more than once"
            )
        if invalid_romantic_relationship_observations:
            raise RuntimeError("an invalid formal romantic relationship was observed")
        claimed_romantic_agents: set[str] = set()
        for relationship in active_romantic_relationships:
            participants = {relationship.agent_a, relationship.agent_b}
            if participants & claimed_romantic_agents:
                raise RuntimeError("an agent has multiple active romantic partners")
            claimed_romantic_agents.update(participants)
        if any(
            record["type"] == EventType.ROMANTIC_RELATIONSHIP_STARTED.value
            and record.get("world_minutes") is None
            for record in romantic_relationship_transition_records
        ):
            raise RuntimeError("a formal romantic relationship has invalid history")
        romantic_keys = [
            (interest.source_agent_id, interest.target_agent_id)
            for interest in final_romantic_interests
        ]
        if len(romantic_keys) != len(set(romantic_keys)):
            raise RuntimeError("duplicate directional romantic records were observed")
        if any(
            not 0 <= interest.attraction <= 100
            or interest.source_agent_id == interest.target_agent_id
            or interest.last_evaluated_interaction_id is None
            for interest in final_romantic_interests
        ):
            raise RuntimeError("an invalid romantic-interest record was observed")
        interests_by_direction = {
            (interest.source_agent_id, interest.target_agent_id): interest
            for interest in final_romantic_interests
        }
        if any(
            (
                interest.mutual_interest_started_at is None
                or interests_by_direction[(target_id, source_id)].mutual_interest_started_at
                is None
            )
            for source_id, target_id in interested_directions
            if (target_id, source_id) in interested_directions
            for interest in [interests_by_direction[(source_id, target_id)]]
        ):
            raise RuntimeError("mutual romantic state was not mirrored")
        if social_action_interruptions:
            raise RuntimeError("a social action was interrupted")
        if max_social_action_age >= 12 * 60:
            raise RuntimeError("an agent appears stuck in a social interaction")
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
        if max(action_switches.values()) >= days * 12:
            raise RuntimeError("action switching is unexpectedly frequent")
        if committed_action_interruptions:
            raise RuntimeError(
                f"a committed action was interrupted: {dict(interruption_transitions)}"
            )
        if invalid_decision_observations:
            raise RuntimeError("an invalid Utility AI evaluation was observed")
        if not (0 <= min_hunger <= max_hunger <= 100) or not (0 <= min_energy <= max_energy <= 100):
            raise RuntimeError("needs left their domain bounds")
        expected_money = (
            settings.initial_agent_money_cents * len(engine.agents)
            + salary_income_cents
            - purchase_cost_cents
            - recurring_expense_cents
            - moving_expense_cents
        )
        if sum(agent.money_cents for agent in engine.agents) != expected_money:
            raise RuntimeError("money conservation failed")
        if duplicate_recurring_expenses:
            raise RuntimeError("a recurring expense period was applied more than once")
        if duplicate_home_changes:
            raise RuntimeError("a residential evaluation changed home more than once")
        if any(
            agent.total_income_cents != salary_income_by_agent[agent.id]
            or agent.total_recurring_expense_cents
            != recurring_expense_by_agent[agent.id]
            or agent.missed_recurring_expense_count
            != missed_expenses_by_agent[agent.id]
            or agent.total_moving_expense_cents
            != moving_expense_by_agent[agent.id]
            or agent.home_change_count != home_changes_by_agent[agent.id]
            for agent in engine.agents
        ):
            raise RuntimeError("persistent economy accounting diverged from events")
        if any(
            agent.housing_cost_cents != HOUSING_PROFILES[agent.home_id].cost_cents
            or agent.housing_comfort != HOUSING_PROFILES[agent.home_id].comfort
            for agent in engine.agents
        ):
            raise RuntimeError("residential profile diverged from the current home")
        expected_food = (
            purchased_units
            + settings.initial_agent_food_units * len(engine.agents)
            - consumed_units
        )
        if sum(agent.food_units for agent in engine.agents) != expected_food:
            raise RuntimeError("food conservation failed")
        if invalid_state_observations:
            raise RuntimeError("invalid work/resource state was observed")
        if event_counts[EventType.MOOD_CHANGED.value] == 0:
            raise RuntimeError("no meaningful mood change was observed")
        if event_counts[EventType.MOOD_CHANGED.value] != sum(
            mood_event_causes.values()
        ):
            raise RuntimeError("mood event accounting diverged")
        if event_counts[EventType.GOAL_STARTED.value] == 0:
            raise RuntimeError("no personal goal was started")
        if duplicate_goal_terminal_events:
            raise RuntimeError("a goal emitted more than one terminal event")
        if invalid_goal_observations:
            raise RuntimeError("an invalid personal goal state was observed")
        return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate a long AI Aquarium run")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Print systemic results and compact per-agent personality metrics",
    )
    parser.add_argument(
        "--metrics",
        action="store_true",
        help="Print only cross-system validation metrics",
    )
    parser.add_argument(
        "--diversity",
        action="store_true",
        help="Print a compact multi-seed goal and sustainability check",
    )
    parser.add_argument(
        "--housing",
        action="store_true",
        help="Print residential mobility and cross-system validation metrics",
    )
    parser.add_argument(
        "--romance",
        action="store_true",
        help="Print romantic-interest and cross-system validation metrics",
    )
    parser.add_argument(
        "--dating",
        action="store_true",
        help="Print formal-romance and compact cross-system validation metrics",
    )
    return parser.parse_args()


def compact_summary(summary: dict[str, object]) -> dict[str, object]:
    utility = summary["utility_ai"]
    assert isinstance(utility, dict)
    metrics = utility["per_agent_metrics"]
    assert isinstance(metrics, dict)
    return {
        "simulated_days": summary["simulated_days"],
        "seed": summary["seed"],
        "event_counts": summary["event_counts"],
        "chosen_actions": utility["chosen_actions"],
        "personality_modifier_counts": utility["personality_modifier_counts"],
        "personality_correlations": utility["personality_correlations"],
        "mood": summary["mood"],
        "goals": summary["goals"],
        "social": summary["social"],
        "per_agent": {
            agent_id: {
                "personality": values["personality"],
                "employment": values["employment"],
                "choices": values["choices"],
                "choice_entropy": values["choice_entropy"],
                "decision_changes": values["decision_changes"],
                "completed_work_shifts": values["completed_work_shifts"],
                "completed_food_purchases": values["completed_food_purchases"],
                "completed_conversations": values["completed_conversations"],
                "distinct_social_partners": values["distinct_social_partners"],
                "average_absolute_personality_adjustment": values[
                    "average_absolute_personality_adjustment"
                ],
                "needs": values["needs"],
                "mood": values["mood"],
                "goal": values["goal"],
                "final_money_cents": values["final_money_cents"],
            }
            for agent_id, values in metrics.items()
        },
        "needs": summary["needs"],
        "resource_totals": summary["resource_totals"],
        "economy": summary["economy"],
        "workplaces": summary["workplaces"],
        "behavior": summary["behavior"],
    }


def metrics_summary(summary: dict[str, object]) -> dict[str, object]:
    utility = summary["utility_ai"]
    mood = summary["mood"]
    goals = summary["goals"]
    social = summary["social"]
    behavior = summary["behavior"]
    economy = summary["economy"]
    assert isinstance(utility, dict)
    assert isinstance(mood, dict)
    assert isinstance(goals, dict)
    assert isinstance(social, dict)
    assert isinstance(behavior, dict)
    assert isinstance(economy, dict)
    trajectories = mood["daily_trajectories"]
    assert isinstance(trajectories, dict)
    mood_metrics = {
        key: value
        for key, value in mood.items()
        if key != "daily_trajectories"
    }
    mood_metrics["trajectory_examples"] = {
        agent_id: trajectories[agent_id]
        for agent_id in ("agent-01", "agent-04", "agent-10")
    }
    goal_metrics = {
        key: value
        for key, value in goals.items()
        if key not in {"transition_records", "per_agent_history", "final_by_agent"}
    }
    histories = goals["per_agent_history"]
    final_goals = goals["final_by_agent"]
    assert isinstance(histories, dict)
    assert isinstance(final_goals, dict)
    economy_trajectories = economy["daily_trajectories"]
    assert isinstance(economy_trajectories, dict)
    economy_metrics = {
        key: value for key, value in economy.items() if key != "daily_trajectories"
    }
    economy_metrics["trajectory_examples"] = {
        agent_id: economy_trajectories[agent_id]
        for agent_id in ("agent-01", "agent-04", "agent-10")
    }
    goal_metrics["per_agent"] = {
        agent_id: {
            "history": [
                {
                    key: transition[key]
                    for key in (
                        "event",
                        "goal_type",
                        "world_minutes",
                        "duration_minutes",
                        "end_reason",
                    )
                }
                for transition in histories.get(agent_id, [])
            ],
            "final": final_goals[agent_id],
        }
        for agent_id in final_goals
    }
    return {
        "simulated_days": summary["simulated_days"],
        "seed": summary["seed"],
        "event_counts": summary["event_counts"],
        "mood": mood_metrics,
        "goals": goal_metrics,
        "social": {
            key: social[key]
            for key in (
                "completed_conversations",
                "conversations_by_agent",
                "relationship_count",
                "affinity_range",
                "average_affinity",
                "positive_relationships",
                "neutral_relationships",
                "negative_relationships",
                "conversation_count_range",
                "conversation_delta_signs",
                "formal_relationships",
                "mean_outcome_components",
                "active_interactions_at_end",
                "max_social_action_age_minutes",
                "social_action_interruptions",
                "invalid_social_observations",
            )
        },
        "sociability_vs_conversations": utility["personality_correlations"],
        "needs": summary["needs"],
        "resource_totals": summary["resource_totals"],
        "economy": economy_metrics,
        "behavior": {
            key: behavior[key]
            for key in (
                "committed_action_interruptions",
                "max_timed_action_age_minutes",
                "agents_without_core_completion",
            )
        },
    }


def housing_summary(summary: dict[str, object]) -> dict[str, object]:
    economy = summary["economy"]
    utility = summary["utility_ai"]
    goals = summary["goals"]
    social = summary["social"]
    resources = summary["resource_totals"]
    assert isinstance(economy, dict)
    assert isinstance(utility, dict)
    assert isinstance(goals, dict)
    assert isinstance(social, dict)
    assert isinstance(resources, dict)
    trajectories = economy["daily_trajectories"]
    per_agent_metrics = utility["per_agent_metrics"]
    initial_homes = economy["initial_home_by_agent"]
    assert isinstance(trajectories, dict)
    assert isinstance(per_agent_metrics, dict)
    assert isinstance(initial_homes, dict)

    agent_summaries: dict[str, object] = {}
    for agent_id, metrics in sorted(per_agent_metrics.items()):
        assert isinstance(metrics, dict)
        agent_economy = metrics["economy"]
        daily = trajectories[agent_id]
        assert isinstance(agent_economy, dict)
        assert isinstance(daily, list)
        change_points: list[dict[str, object]] = []
        previous_count = 0
        for day_index, observation in enumerate(daily, start=1):
            assert isinstance(observation, dict)
            count = int(observation["home_change_count"])
            if count > previous_count:
                change_points.append({"day": day_index, **observation})
            previous_count = count
        agent_summaries[agent_id] = {
            "initial_home_id": initial_homes[agent_id],
            "final": agent_economy,
            "change_points": change_points,
            "first_day": daily[0],
            "last_day": daily[-1],
            "needs": metrics["needs"],
            "completed_work_shifts": metrics["completed_work_shifts"],
            "completed_food_purchases": metrics["completed_food_purchases"],
            "completed_conversations": metrics["completed_conversations"],
        }

    return {
        "simulated_days": summary["simulated_days"],
        "seed": summary["seed"],
        "event_counts": {
            event_type: summary["event_counts"].get(event_type, 0)
            for event_type in (
                EventType.HOME_CHANGED.value,
                EventType.RECURRING_EXPENSE_PAID.value,
                EventType.RECURRING_EXPENSE_MISSED.value,
                EventType.WORK_FINISHED.value,
                EventType.FOOD_PURCHASED.value,
                EventType.CONVERSATION_FINISHED.value,
            )
        },
        "mobility": {
            key: economy[key]
            for key in (
                "home_changes",
                "home_changes_by_agent",
                "agents_never_moved",
                "average_housing_cost_cents",
                "average_housing_comfort",
                "final_home_distribution",
                "balance_range_cents",
                "balance_dispersion_cents",
                "average_balance_cents",
                "average_reserve_days",
                "minimum_reserve_days",
                "missed_by_agent",
            )
        },
        "resources": {
            key: resources[key]
            for key in (
                "minimum_agent_money_cents",
                "agents_that_reached_zero_money",
                "moving_expense_cents",
                "duplicate_salary_payments",
                "duplicate_recurring_expenses",
                "duplicate_home_changes",
                "invalid_state_observations",
            )
        },
        "needs": summary["needs"],
        "goals": {
            key: goals[key]
            for key in (
                "started_by_type",
                "completed_by_type",
                "abandoned_by_type",
                "duplicate_terminal_events",
                "invalid_observations",
            )
        },
        "social": {
            key: social[key]
            for key in (
                "completed_conversations",
                "formal_relationships",
                "positive_relationships",
                "neutral_relationships",
                "negative_relationships",
                "active_interactions_at_end",
                "social_action_interruptions",
                "invalid_social_observations",
            )
        },
        "behavior": summary["behavior"],
        "per_agent": agent_summaries,
    }


def romance_summary(summary: dict[str, object]) -> dict[str, object]:
    romance = summary["romance"]
    social = summary["social"]
    goals = summary["goals"]
    resources = summary["resource_totals"]
    economy = summary["economy"]
    behavior = summary["behavior"]
    assert isinstance(romance, dict)
    assert isinstance(social, dict)
    assert isinstance(goals, dict)
    assert isinstance(resources, dict)
    assert isinstance(economy, dict)
    assert isinstance(behavior, dict)
    trajectories = romance["daily_trajectories"]
    top_attractions = romance["top_directional_attractions"]
    formal_relationships = romance["formal_relationships"]
    assert isinstance(trajectories, dict)
    assert isinstance(top_attractions, list)
    assert isinstance(formal_relationships, dict)
    formal_trajectories = formal_relationships["daily_trajectories"]
    assert isinstance(formal_trajectories, dict)
    trajectory_keys = [
        str(item["direction"])
        for item in top_attractions[:5]
        if isinstance(item, dict) and "direction" in item
    ]
    def trajectory_checkpoints(values: object) -> object:
        if not isinstance(values, list):
            return values
        checkpoints = {1, 7, 14, 21, 30, 45, 60, 75, 100}
        selected: list[object] = []
        previous_state: object = None
        for observation in values:
            if not isinstance(observation, dict):
                continue
            day = observation.get("day")
            state = observation.get("state")
            if day in checkpoints or state != previous_state:
                selected.append(observation)
            previous_state = state
        if values and values[-1] not in selected:
            selected.append(values[-1])
        return selected
    return {
        "simulated_days": summary["simulated_days"],
        "seed": summary["seed"],
        "romance": {
            key: value
            for key, value in romance.items()
            if key not in {"daily_trajectories", "formal_relationships"}
        },
        "formal_relationships": {
            key: value
            for key, value in formal_relationships.items()
            if key != "daily_trajectories"
        },
        "relationship_trajectory_examples": {
            key: trajectory_checkpoints(values)
            for key, values in formal_trajectories.items()
        },
        "romantic_trajectory_examples": {
            key: trajectory_checkpoints(trajectories[key])
            for key in trajectory_keys
            if key in trajectories
        },
        "social": {
            key: social[key]
            for key in (
                "completed_conversations",
                "conversation_count_range",
                "busiest_pair_share",
                "top_five_pair_share",
                "distinct_partners_by_agent",
                "formal_relationships",
                "social_action_interruptions",
                "invalid_social_observations",
            )
        },
        "goals": {
            "completed_by_type": goals["completed_by_type"],
            "abandoned_by_type": goals["abandoned_by_type"],
            "duplicate_terminal_events": goals["duplicate_terminal_events"],
            "invalid_observations": goals["invalid_observations"],
        },
        "needs": summary["needs"],
        "resources": {
            key: resources[key]
            for key in (
                "completed_work_shifts",
                "recurring_expense_misses",
                "minimum_agent_money_cents",
                "maximum_agent_money_cents",
                "agents_that_reached_zero_money",
                "duplicate_salary_payments",
                "duplicate_recurring_expenses",
                "duplicate_home_changes",
                "invalid_state_observations",
            )
        },
        "economy": {
            key: economy[key]
            for key in (
                "average_balance_cents",
                "average_reserve_days",
                "minimum_reserve_days",
                "balance_range_cents",
                "balance_dispersion_cents",
                "home_changes",
            )
        },
        "purchases": summary["event_counts"].get(
            EventType.FOOD_PURCHASED.value, 0
        ),
        "behavior": {
            key: behavior[key]
            for key in (
                "committed_action_interruptions",
                "max_timed_action_age_minutes",
                "agents_without_core_completion",
            )
        },
    }


def dating_summary(summary: dict[str, object]) -> dict[str, object]:
    romance = summary["romance"]
    social = summary["social"]
    goals = summary["goals"]
    resources = summary["resource_totals"]
    economy = summary["economy"]
    behavior = summary["behavior"]
    utility = summary["utility_ai"]
    assert isinstance(romance, dict)
    assert isinstance(social, dict)
    assert isinstance(goals, dict)
    assert isinstance(resources, dict)
    assert isinstance(economy, dict)
    assert isinstance(behavior, dict)
    assert isinstance(utility, dict)
    formal = romance["formal_relationships"]
    assert isinstance(formal, dict)
    trajectories = formal["daily_trajectories"]
    assert isinstance(trajectories, dict)

    checkpoints = {1, 7, 14, 21, 30, 45, 60, 75, 100}
    relationship_trajectories: dict[str, list[object]] = {}
    for pair, observations in trajectories.items():
        assert isinstance(observations, list)
        selected: list[object] = []
        previous_state: object = None
        for observation in observations:
            assert isinstance(observation, dict)
            day = observation.get("day")
            state = observation.get("state")
            if day in checkpoints or state != previous_state:
                selected.append(observation)
            previous_state = state
        if observations and observations[-1] not in selected:
            selected.append(observations[-1])
        relationship_trajectories[str(pair)] = selected

    return {
        "simulated_days": summary["simulated_days"],
        "seed": summary["seed"],
        "directional_romance": {
            key: romance[key]
            for key in (
                "transitions",
                "directional_records",
                "interested_directions",
                "unilateral_interests",
                "unilateral_directions",
                "mutual_interest_pairs",
                "mutual_pairs",
                "agents_without_interest",
                "average_attraction",
                "maximum_attraction",
                "top_directional_attractions",
                "incoming_interest_by_agent",
                "duplicate_transition_events",
            )
        },
        "formal_relationships": {
            key: value
            for key, value in formal.items()
            if key != "daily_trajectories"
        },
        "relationship_trajectory_examples": relationship_trajectories,
        "social": {
            key: social[key]
            for key in (
                "completed_conversations",
                "conversations_by_agent",
                "conversation_count_range",
                "busiest_pair_share",
                "top_five_pair_share",
                "distinct_partners_by_agent",
                "affinity_range",
                "average_affinity",
                "positive_relationships",
                "neutral_relationships",
                "negative_relationships",
                "formal_relationships",
                "active_interactions_at_end",
                "social_action_interruptions",
                "invalid_social_observations",
            )
        },
        "sociability_vs_conversations": utility["personality_correlations"],
        "goals": {
            key: goals[key]
            for key in (
                "started_by_type",
                "completed_by_type",
                "abandoned_by_type",
                "duplicate_terminal_events",
                "invalid_observations",
            )
        },
        "needs": summary["needs"],
        "resources": {
            key: resources[key]
            for key in (
                "completed_work_shifts",
                "recurring_expense_misses",
                "minimum_agent_money_cents",
                "maximum_agent_money_cents",
                "agents_that_reached_zero_money",
                "duplicate_salary_payments",
                "duplicate_recurring_expenses",
                "duplicate_home_changes",
                "invalid_state_observations",
            )
        },
        "economy": {
            key: economy[key]
            for key in (
                "average_balance_cents",
                "average_reserve_days",
                "minimum_reserve_days",
                "balance_range_cents",
                "balance_dispersion_cents",
                "home_changes",
            )
        },
        "purchases": summary["event_counts"].get(
            EventType.FOOD_PURCHASED.value, 0
        ),
        "behavior": {
            key: behavior[key]
            for key in (
                "committed_action_interruptions",
                "max_timed_action_age_minutes",
                "agents_without_core_completion",
            )
        },
    }


def diversity_summary(summary: dict[str, object]) -> dict[str, object]:
    goals = summary["goals"]
    social = summary["social"]
    resources = summary["resource_totals"]
    behavior = summary["behavior"]
    assert isinstance(goals, dict)
    assert isinstance(social, dict)
    assert isinstance(resources, dict)
    assert isinstance(behavior, dict)
    return {
        "simulated_days": summary["simulated_days"],
        "seed": summary["seed"],
        "goals": {
            key: goals[key]
            for key in (
                "started_by_type",
                "completed_by_type",
                "abandoned_by_type",
                "distinct_types_started",
                "final_status_counts",
                "duration_minutes_by_type",
                "average_utility_adjustment_by_action",
                "changed_choice_count",
                "duplicate_terminal_events",
                "invalid_observations",
            )
        },
        "event_counts": {
            event_type: summary["event_counts"].get(event_type, 0)
            for event_type in (
                EventType.WORK_FINISHED.value,
                EventType.FOOD_PURCHASED.value,
                EventType.CONVERSATION_FINISHED.value,
                EventType.RECURRING_EXPENSE_PAID.value,
                EventType.RECURRING_EXPENSE_MISSED.value,
                EventType.FINANCIAL_RESERVE_LOW.value,
                EventType.HOME_CHANGED.value,
            )
        },
        "needs": summary["needs"],
        "resources": {
            key: resources[key]
            for key in (
                "minimum_agent_money_cents",
                "recurring_expense_cents",
                "moving_expense_cents",
                "agents_that_reached_zero_money",
                "duplicate_salary_payments",
                "duplicate_recurring_expenses",
                "duplicate_home_changes",
                "invalid_state_observations",
            )
        },
        "economy": {
            key: summary["economy"][key]
            for key in (
                "average_income_cents",
                "average_expense_cents",
                "average_balance_cents",
                "average_reserve_days",
                "minimum_reserve_days",
                "average_net_worth_cents",
                "missed_by_agent",
                "home_changes",
                "agents_never_moved",
                "average_housing_cost_cents",
                "average_housing_comfort",
                "balance_dispersion_cents",
            )
        },
        "social": {
            key: social[key]
            for key in (
                "completed_conversations",
                "active_interactions_at_end",
                "max_social_action_age_minutes",
                "social_action_interruptions",
                "invalid_social_observations",
            )
        },
        "behavior": {
            key: behavior[key]
            for key in (
                "committed_action_interruptions",
                "max_timed_action_age_minutes",
                "agents_without_core_completion",
            )
        },
    }


if __name__ == "__main__":
    arguments = parse_args()
    result = asyncio.run(run(arguments.days, arguments.seed))
    if arguments.housing:
        result = housing_summary(result)
    elif arguments.dating:
        result = dating_summary(result)
    elif arguments.romance:
        result = romance_summary(result)
    elif arguments.metrics:
        result = metrics_summary(result)
    elif arguments.diversity:
        result = diversity_summary(result)
    elif arguments.compact:
        result = compact_summary(result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
