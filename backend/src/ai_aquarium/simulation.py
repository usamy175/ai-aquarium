import asyncio
import logging
import math
import time
from collections import deque
from contextlib import suppress

from ai_aquarium.actions import ActionEvent, ActionExecutor
from ai_aquarium.clock import WorldClock
from ai_aquarium.config import Settings
from ai_aquarium.decision_engine import DecisionContext, UtilityDecisionEngine
from ai_aquarium.domain import (
    ActionStatus,
    ActionType,
    AgentState,
    EventType,
    Location,
    LocationFunction,
    RelationshipState,
    RomanticInterestState,
    RomanticRelationshipState,
    SocialInteractionPhase,
    SocialMemoryType,
    WebSocketEnvelope,
    WorldEvent,
    WorldSnapshot,
)
from ai_aquarium.economy import (
    EconomyEvent,
    EconomyParameters,
    PersonalEconomySystem,
)
from ai_aquarium.employment import (
    EmploymentService,
    WorkPolicy,
    generate_employment,
    migrate_employment,
)
from ai_aquarium.event_scoring import EventScoringSystem
from ai_aquarium.events import EventFactory
from ai_aquarium.goals import GoalTransition, PersonalGoalSystem
from ai_aquarium.mood import (
    MoodCause,
    MoodParameters,
    advance_mood,
    apply_mood_stimulus,
    conversation_mood_stimulus,
    stimulus_for_event,
)
from ai_aquarium.needs import NeedAlert, advance_agent_needs
from ai_aquarium.operations import SimulationHealth, SimulationMonitor
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.resources import AgentResourceService, FoodMarketPolicy
from ai_aquarium.romance import RomanticOutcome, RomanticSystem
from ai_aquarium.romantic_relationships import (
    RomanticRelationshipOutcome,
    RomanticRelationshipSystem,
)
from ai_aquarium.social import SocialOutcome, SocialParameters, SocialSystem
from ai_aquarium.world import (
    MAP_HEIGHT,
    MAP_WIDTH,
    choose_destination,
    create_agents,
    create_locations,
    point_inside,
)


class SimulationEngine:
    """Authoritative application service for the running simulation."""

    def __init__(self, settings: Settings, repository: WorldRepository) -> None:
        self.settings = settings
        self.repository = repository
        self.locations = create_locations()
        self.resource_service = AgentResourceService(
            FoodMarketPolicy(
                unit_price_cents=settings.food_unit_price_cents,
                purchase_units=settings.food_purchase_units,
                hunger_recovery_per_unit=settings.food_hunger_recovery_per_unit,
                low_money_threshold_cents=settings.low_money_threshold_cents,
                low_food_threshold_units=settings.low_food_threshold_units,
            )
        )
        self.employment_service = EmploymentService(
            WorkPolicy(
                commute_lead_minutes=settings.work_commute_lead_minutes,
                latest_start_grace_minutes=settings.work_latest_start_grace_minutes,
            )
        )
        self.action_executor = ActionExecutor(
            self.resource_service, self.employment_service
        )
        self.economy_system = PersonalEconomySystem(
            self.resource_service,
            EconomyParameters(
                period_days=settings.recurring_expense_period_days,
                basic_expense_cents=settings.basic_recurring_expense_cents,
                reserve_low_days=settings.financial_reserve_low_days,
                housing_evaluation_period_days=(
                    settings.housing_evaluation_period_days
                ),
                moving_cost_cents=settings.housing_moving_cost_cents,
                move_cooldown_days=settings.housing_move_cooldown_days,
                upgrade_stable_periods=settings.housing_upgrade_stable_periods,
                downgrade_pressure_periods=(
                    settings.housing_downgrade_pressure_periods
                ),
                upgrade_reserve_days=settings.housing_upgrade_reserve_days,
                upgrade_projected_reserve_days=(
                    settings.housing_upgrade_projected_reserve_days
                ),
                upgrade_coverage_ratio=(
                    settings.housing_upgrade_coverage_ratio
                ),
            ),
        )
        self.decision_engine = UtilityDecisionEngine()
        self.mood_parameters = MoodParameters()
        persisted = repository.load(settings.recent_event_limit)
        if persisted is None:
            self.event_scoring_system = EventScoringSystem()
            self.seed = settings.seed
            self.goal_system = PersonalGoalSystem(self.seed)
            self.clock = WorldClock()
            self.agents = create_agents(
                self.seed,
                self.locations,
                initial_money_cents=settings.initial_agent_money_cents,
                initial_food_units=settings.initial_agent_food_units,
            )
            for agent in self.agents:
                agent.goal_available_at = (
                    self.clock.total_minutes
                    + self.goal_system.parameters.initial_selection_delay_minutes
                )
            self.events: deque[WorldEvent] = deque(maxlen=settings.recent_event_limit)
            self.event_factory = EventFactory()
            self._unpersisted_events: list[WorldEvent] = []
            self._emit(EventType.WORLD_STARTED, importance=55)
            for agent in self.agents:
                self._emit_destination(agent)
        else:
            self.event_scoring_system = EventScoringSystem(
                persisted.event_scoring_state
            )
            if persisted.event_scoring_state is None:
                self.event_scoring_system.replay(persisted.events)
            self.seed = persisted.seed
            self.goal_system = PersonalGoalSystem(self.seed)
            self.clock = WorldClock(persisted.total_minutes)
            self.agents = persisted.agents
            self.events = deque(persisted.events, maxlen=settings.recent_event_limit)
            self.event_factory = EventFactory(persisted.event_sequence)
            self._unpersisted_events = []
            self._emit(EventType.WORLD_RESUMED, importance=45)

        self._employment_assignments = generate_employment(
            self.seed, [agent.id for agent in self.agents]
        )
        self._validate_employment_locations()
        for agent in self.agents:
            self.economy_system.migrate(agent, self.clock.total_minutes)

        self.social_system = SocialSystem(
            self.seed,
            relationships=([] if persisted is None else persisted.relationships),
            active_interactions=(
                [] if persisted is None else persisted.active_social_interactions
            ),
            parameters=SocialParameters(
                perception_radius=settings.social_perception_radius,
                conversation_distance=settings.social_conversation_distance,
                conversation_duration_minutes=(
                    settings.social_conversation_duration_minutes
                ),
                general_cooldown_minutes=settings.social_general_cooldown_minutes,
                pair_cooldown_minutes=settings.social_pair_cooldown_minutes,
                memory_limit=settings.social_memory_limit,
            ),
        )
        self.romantic_system = RomanticSystem(
            self.seed,
            interests=([] if persisted is None else persisted.romantic_interests),
        )
        self.romantic_relationship_system = RomanticRelationshipSystem(
            relationships=(
                [] if persisted is None else persisted.romantic_relationships
            ),
        )
        self.social_system.migrate_legacy_relationships(
            self.agents, self.clock.total_minutes
        )
        social_resets = self.social_system.normalize(
            self.agents, self.clock.total_minutes
        )
        for agent in self.agents:
            if agent.id in social_resets:
                self.action_executor.begin_wander(agent, self.clock.total_minutes)
                self._migrate_employment(agent)
                self._assign_wander_destination(agent, increment_journey=True)
                continue
            if agent.current_action == ActionType.SOCIALIZE:
                self._migrate_employment(agent)
                continue
            was_reset = self.action_executor.normalize_persisted_state(
                agent, self.clock.total_minutes
            )
            if was_reset:
                self._migrate_employment(agent)
                self._assign_wander_destination(agent, increment_journey=True)
                continue
            self._migrate_employment(agent)

        self._lock = asyncio.Lock()
        self._subscribers: set[asyncio.Queue[WebSocketEnvelope]] = set()
        self._runner: asyncio.Task[None] | None = None
        self._elapsed_since_save = 0.0
        self.monitor = SimulationMonitor(
            stale_tick_seconds=settings.health_stale_tick_seconds,
            stale_save_seconds=settings.health_stale_save_seconds,
            recovered_error_seconds=settings.health_recovered_error_seconds,
        )

    def health(self) -> SimulationHealth:
        return self.monitor.snapshot(
            task_alive=self._runner is not None and not self._runner.done()
        )

    def _emit(
        self,
        event_type: EventType,
        *,
        agent: AgentState | None = None,
        location_id: str | None = None,
        metadata: dict[str, str | int | float | bool | None] | None = None,
        importance: int = 20,
        agent_ids: list[str] | None = None,
    ) -> WorldEvent:
        event = self.event_factory.create(
            event_type,
            self.clock.snapshot(),
            agent_ids=agent_ids if agent_ids is not None else ([agent.id] if agent else []),
            location_id=location_id,
            metadata=metadata,
            importance=importance,
        )
        self.events.append(event)
        self._unpersisted_events.append(event)
        self.event_scoring_system.score(event)
        return event

    def _emit_destination(self, agent: AgentState) -> None:
        location_name = next(
            location.name for location in self.locations if location.id == agent.destination_id
        )
        self._emit(
            EventType.DESTINATION_CHOSEN,
            agent=agent,
            location_id=agent.destination_id,
            metadata={"agent_name": agent.name, "destination_name": location_name},
            importance=12,
        )

    def snapshot(self) -> WorldSnapshot:
        return WorldSnapshot(
            seed=self.seed,
            time=self.clock.snapshot(),
            map_width=MAP_WIDTH,
            map_height=MAP_HEIGHT,
            locations=self.locations,
            agents=[agent.model_copy(deep=True) for agent in self.agents],
            relationships=self.social_system.relationship_snapshots(),
            romantic_interests=self.romantic_system.snapshots(),
            romantic_relationships=(
                self.romantic_relationship_system.snapshots()
            ),
            active_social_interactions=self.social_system.interaction_snapshots(),
            events=list(reversed(self.events)),
            scored_events=self.event_scoring_system.recent_snapshots(),
            story_threads=self.event_scoring_system.thread_snapshots(),
        )

    async def start(self) -> None:
        if self.monitor.fatal:
            raise RuntimeError("restart the process to reload the last durable world")
        if self._runner is None:
            await self._save()
            self.monitor.running = True
            self._runner = asyncio.create_task(self._run(), name="ai-aquarium-simulation")

    async def stop(self) -> None:
        self.monitor.running = False
        if self._runner is not None:
            self._runner.cancel()
            with suppress(asyncio.CancelledError):
                await self._runner
            self._runner = None
        try:
            # A failed tick may have partially mutated memory. Keep the last durable world.
            if not self.monitor.fatal:
                async with self._lock:
                    await self._save()
        finally:
            self.repository.close()

    async def step(self, real_seconds: float) -> WorldSnapshot:
        async with self._lock:
            interval_start = self.clock.total_minutes
            simulated_minutes = real_seconds * self.settings.minutes_per_real_second
            self.clock.advance(real_seconds, self.settings.minutes_per_real_second)
            interval_end = self.clock.total_minutes
            for agent in self.agents:
                advance_mood(agent, interval_end, self.mood_parameters)
                alerts = advance_agent_needs(
                    agent,
                    simulated_minutes,
                    hunger_increase_per_minute=(
                        self.settings.hunger_increase_per_sim_minute
                    ),
                    energy_decrease_per_minute=(
                        self.settings.energy_decrease_per_sim_minute
                    ),
                )
                for alert in alerts:
                    self._emit_need_alert(agent, alert)
                self._emit_economy_events(
                    agent,
                    self.economy_system.advance(agent, interval_end),
                )
                if (
                    agent.current_action == ActionType.WANDER
                    and agent.social_interaction_id is None
                ):
                    self._emit_economy_events(
                        agent,
                        self.economy_system.evaluate_housing(
                            agent, interval_end
                        ),
                    )
            self._advance_personal_goals(
                elapsed_minutes=simulated_minutes,
                world_minutes=interval_end,
            )
            self._advance_social_interactions(
                real_seconds=real_seconds,
                interval_end=interval_end,
            )
            for agent in self.agents:
                if agent.current_action == ActionType.SOCIALIZE:
                    continue
                self._advance_agent_action(
                    agent,
                    real_seconds=real_seconds,
                    interval_start=interval_start,
                    interval_end=interval_end,
                )
            for agent in self.agents:
                self._emit_economy_events(
                    agent,
                    self.economy_system.observe_reserve(agent),
                )
            self._elapsed_since_save += real_seconds
            if self._elapsed_since_save >= self.settings.save_interval_seconds:
                await self._save()
                self._elapsed_since_save = 0.0
            snapshot = self.snapshot()
        self._broadcast(snapshot)
        return snapshot

    def subscribe(self) -> asyncio.Queue[WebSocketEnvelope]:
        queue: asyncio.Queue[WebSocketEnvelope] = asyncio.Queue(maxsize=1)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[WebSocketEnvelope]) -> None:
        self._subscribers.discard(queue)

    def _advance_agent_action(
        self,
        agent: AgentState,
        *,
        real_seconds: float,
        interval_start: float,
        interval_end: float,
    ) -> None:
        if agent.current_action == ActionType.WANDER:
            world_time = self.clock.snapshot()
            work_day = self.employment_service.available_work_day(agent, world_time)
            unavailable_social_ids = {
                candidate.id
                for candidate in self.agents
                if self.employment_service.available_work_day(candidate, world_time)
                is not None
            }
            social_opportunity = self.social_system.choose_partner(
                agent,
                self.agents,
                world_minutes=world_time.total_minutes,
                world_hour=world_time.hour,
                unavailable_agent_ids=unavailable_social_ids,
                interested_target_ids=self.romantic_system.interested_targets(
                    agent.id
                ),
                dating_partner_ids=(
                    {dating_partner}
                    if (
                        dating_partner
                        := self.romantic_relationship_system.active_partner(agent.id)
                    )
                    is not None
                    else set()
                ),
            )
            context = DecisionContext(
                world_time=world_time,
                food_available=self.action_executor.is_available(agent, ActionType.EAT),
                can_afford_food=self.action_executor.is_available(
                    agent, ActionType.BUY_FOOD
                ),
                work_available=work_day is not None,
                work_urgency=self.employment_service.work_urgency(agent, world_time),
                food_package_price_cents=(
                    self.resource_service.policy.package_price_cents
                ),
                financial_reserve_days=agent.financial_reserve_days,
                decision_seed=self.seed,
                social_target_id=(
                    social_opportunity.target_agent_id
                    if social_opportunity is not None
                    else None
                ),
                social_opportunity_score=(
                    social_opportunity.score if social_opportunity is not None else 0.0
                ),
                social_distance_score=(
                    social_opportunity.distance_score
                    if social_opportunity is not None
                    else 0.0
                ),
                social_affinity_score=(
                    social_opportunity.affinity_score
                    if social_opportunity is not None
                    else 0.0
                ),
                social_novelty_score=(
                    social_opportunity.novelty_score
                    if social_opportunity is not None
                    else 0.0
                ),
            )
            evaluation = self.decision_engine.evaluate(agent, context)
            agent.last_decision = evaluation
            selected_action = evaluation.chosen_action
            if selected_action == ActionType.SOCIALIZE:
                selected = next(
                    item
                    for item in evaluation.actions
                    if item.action == ActionType.SOCIALIZE
                )
                if selected.target_agent_id is not None and self._start_social_action(
                    agent, selected.target_agent_id, interval_end
                ):
                    return
                self._advance_wander(agent, real_seconds)
                return
            if selected_action != ActionType.WANDER:
                self._start_action(agent, selected_action, interval_end)
                return
            self._advance_wander(agent, real_seconds)
            return

        if (
            agent.current_action in {
                ActionType.SLEEP,
                ActionType.BUY_FOOD,
                ActionType.WORK,
            }
            and agent.action_status == ActionStatus.MOVING_TO_TARGET
        ):
            if self._move_toward_target(agent, real_seconds):
                self._emit_arrival(agent)
                self._begin_target_action_execution(agent, interval_end)
            return

        if (
            agent.current_action == ActionType.WORK
            and agent.action_status == ActionStatus.WAITING_TO_START
        ):
            self._advance_waiting_worker(agent, interval_end)
            return

        update = self.action_executor.advance(agent, interval_start, interval_end)
        self._emit_action_events(agent, update.events)
        if update.completed:
            self._begin_wander(agent, interval_end)

    def _start_action(
        self, agent: AgentState, action: ActionType, world_minutes: float
    ) -> None:
        current_location = self._location_at(agent)
        if action in {ActionType.SLEEP, ActionType.BUY_FOOD, ActionType.WORK}:
            target_location = (
                self._location_by_id(agent.home_id)
                if action == ActionType.SLEEP
                else (
                    self._location_by_function(LocationFunction.FOOD_RETAIL)
                    if action == ActionType.BUY_FOOD
                    else self._location_by_id(agent.workplace_id)
                )
            )
            is_at_target = self._contains(target_location, agent.x, agent.y)
            agent.destination_id = target_location.id
            agent.target_x, agent.target_y = point_inside(
                target_location, self.seed, agent.id, agent.journey_index + 1
            )
            duration_minutes: float | None = None
            if action == ActionType.WORK:
                work_day = self.employment_service.start_work_day(
                    agent, world_minutes
                )
                duration_minutes = (
                    self.employment_service.shift_end_total(agent, work_day)
                    - self.employment_service.shift_start_total(agent, work_day)
                )
            events = self.action_executor.begin(
                agent,
                action,
                world_minutes,
                requires_travel=(not is_at_target or action == ActionType.WORK),
                duration_minutes=duration_minutes,
            )
            if action == ActionType.WORK and not is_at_target:
                self._emit_work_commute(agent)
            if is_at_target:
                agent.target_x = agent.x
                agent.target_y = agent.y
                if action == ActionType.WORK:
                    self._begin_target_action_execution(agent, world_minutes)
                else:
                    agent.activity = (
                        "Dormindo"
                        if action == ActionType.SLEEP
                        else "Comprando comida"
                    )
            else:
                agent.activity = (
                    f"Indo dormir em {target_location.name}"
                    if action == ActionType.SLEEP
                    else (
                        f"Indo comprar comida em {target_location.name}"
                        if action == ActionType.BUY_FOOD
                        else f"Indo trabalhar em {target_location.name}"
                    )
                )
                self._emit_destination(agent)
            self._emit_action_events(agent, events)
            return

        agent.target_x = agent.x
        agent.target_y = agent.y
        agent.destination_id = current_location.id if current_location else None
        events = self.action_executor.begin(agent, action, world_minutes)
        agent.activity = "Comendo" if action == ActionType.EAT else "Descansando"
        self._emit_action_events(agent, events)

    def _start_social_action(
        self,
        initiator: AgentState,
        partner_id: str,
        world_minutes: float,
    ) -> bool:
        partner = next(
            (candidate for candidate in self.agents if candidate.id == partner_id),
            None,
        )
        if partner is None:
            return False
        midpoint_x = (initiator.x + partner.x) / 2
        midpoint_y = (initiator.y + partner.y) / 2
        location = self._location_containing_point(midpoint_x, midpoint_y)
        interaction = self.social_system.reserve(
            initiator,
            partner,
            world_minutes=world_minutes,
            location_id=location.id if location is not None else None,
        )
        if interaction is None:
            return False
        self._emit(
            EventType.SOCIAL_APPROACH_STARTED,
            agent_ids=[initiator.id, partner.id],
            location_id=interaction.location_id,
            metadata={
                "initiator_name": initiator.name,
                "partner_name": partner.name,
                "duration_minutes": interaction.duration_minutes,
                "distance": round(
                    math.hypot(initiator.x - partner.x, initiator.y - partner.y),
                    2,
                ),
            },
            importance=28,
        )
        return True

    def _advance_social_interactions(
        self,
        *,
        real_seconds: float,
        interval_end: float,
    ) -> None:
        agents_by_id = {agent.id: agent for agent in self.agents}
        interactions = list(self.social_system.active_interactions.values())
        for interaction in interactions:
            first = agents_by_id.get(interaction.initiator_id)
            second = agents_by_id.get(interaction.partner_id)
            if first is None or second is None:
                self.social_system.active_interactions.pop(interaction.id, None)
                continue
            if interaction.phase == SocialInteractionPhase.APPROACHING:
                first_arrived = self._move_toward_target(first, real_seconds)
                second_arrived = self._move_toward_target(second, real_seconds)
                close_enough = (
                    math.hypot(first.x - second.x, first.y - second.y)
                    <= self.social_system.parameters.conversation_distance
                )
                if not ((first_arrived and second_arrived) or close_enough):
                    continue
                location = self._location_at(first) or self._location_at(second)
                if location is not None:
                    interaction.location_id = location.id
                    first.destination_id = location.id
                    second.destination_id = location.id
                if self.social_system.start_conversation(
                    interaction, first, second, interval_end
                ):
                    self._emit(
                        EventType.CONVERSATION_STARTED,
                        agent_ids=[first.id, second.id],
                        location_id=interaction.location_id,
                        metadata={
                            "initiator_name": first.name,
                            "partner_name": second.name,
                            "duration_minutes": interaction.duration_minutes,
                        },
                        importance=38,
                    )
                continue

            if not self.social_system.advance_conversation(
                interaction, first, second, interval_end
            ):
                continue
            outcome = self.social_system.complete(
                interaction, first, second, interval_end
            )
            if not outcome.applied:
                self._begin_wander(first, interval_end)
                self._begin_wander(second, interval_end)
                continue
            metadata: dict[str, str | int | float | bool | None] = {
                "initiator_name": first.name,
                "partner_name": second.name,
                "duration_minutes": interaction.duration_minutes,
                "affinity_before": round(outcome.affinity_before, 2),
                "affinity_delta": outcome.affinity_delta,
                "affinity_after": outcome.affinity_after,
                "compatibility": outcome.compatibility,
                "mood_component": outcome.mood_component,
                "significance": outcome.significance,
                "relationship_state_before": (
                    outcome.relationship_state_before.value
                ),
                "relationship_state_after": outcome.relationship_state_after.value,
            }
            self._emit(
                EventType.CONVERSATION_FINISHED,
                agent_ids=[first.id, second.id],
                location_id=interaction.location_id,
                metadata=metadata,
                importance=42,
            )
            self._record_goal_event(
                first,
                EventType.CONVERSATION_FINISHED,
                related_agent_id=second.id,
            )
            self._record_goal_event(
                second,
                EventType.CONVERSATION_FINISHED,
                related_agent_id=first.id,
            )
            self._emit(
                EventType.AFFINITY_CHANGED,
                agent_ids=[first.id, second.id],
                location_id=interaction.location_id,
                metadata=metadata,
                importance=max(32, outcome.significance),
            )
            romantic_outcome = self.romantic_system.record_conversation(
                first,
                second,
                self.social_system.relationship_between(first.id, second.id),
                interaction_id=interaction.id,
                world_minutes=interval_end,
                mood_component=outcome.mood_component,
            )
            self._emit_romantic_outcome(
                romantic_outcome,
                first,
                second,
                interaction.location_id,
            )
            romantic_relationship_outcome = (
                self.romantic_relationship_system.record_conversation(
                    first,
                    second,
                    self.social_system.relationship_between(first.id, second.id),
                    self.romantic_system.interest_between(first.id, second.id),
                    self.romantic_system.interest_between(second.id, first.id),
                    interaction_id=interaction.id,
                    world_minutes=interval_end,
                    mood_component=outcome.mood_component,
                )
            )
            self._emit_romantic_relationship_outcome(
                romantic_relationship_outcome,
                first,
                second,
                interaction.location_id,
            )
            conversation_stimulus = conversation_mood_stimulus(
                outcome.affinity_delta,
                self.mood_parameters,
            )
            if conversation_stimulus is not None:
                cause, delta = conversation_stimulus
                self._apply_mood_change(
                    first,
                    delta=delta,
                    cause=cause,
                    source_event_type=EventType.CONVERSATION_FINISHED,
                    related_agent=second,
                )
                self._apply_mood_change(
                    second,
                    delta=delta,
                    cause=cause,
                    source_event_type=EventType.CONVERSATION_FINISHED,
                    related_agent=first,
                )
            self._emit_relationship_transition(
                outcome,
                first,
                second,
                interaction.location_id,
            )
            self._begin_wander(first, interval_end)
            self._begin_wander(second, interval_end)

    def _emit_romantic_outcome(
        self,
        outcome: RomanticOutcome,
        first: AgentState,
        second: AgentState,
        location_id: str | None,
    ) -> None:
        if not outcome.applied:
            return
        agents_by_id = {first.id: first, second.id: second}
        for update in outcome.directional_updates:
            transition = update.transition
            if transition is None:
                continue
            source = agents_by_id[update.source_agent_id]
            target = agents_by_id[update.target_agent_id]
            event_type = (
                EventType.ROMANTIC_INTEREST_FORMED
                if transition.current_state == RomanticInterestState.INTERESTED
                else EventType.ROMANTIC_INTEREST_ENDED
            )
            self._emit(
                event_type,
                agent_ids=[source.id, target.id],
                location_id=location_id,
                metadata={
                    "source_agent_id": source.id,
                    "source_agent_name": source.name,
                    "target_agent_id": target.id,
                    "target_agent_name": target.name,
                    "attraction_before": update.attraction_before,
                    "attraction_delta": update.attraction_delta,
                    "attraction_after": update.attraction_after,
                    "compatibility": update.compatibility,
                    "recent_consistency": update.recent_consistency,
                    "interaction_id": transition.interaction_id,
                },
                importance=68 if event_type == EventType.ROMANTIC_INTEREST_FORMED else 58,
            )

        mutual = outcome.mutual_transition
        if mutual is None:
            return
        agent_a = agents_by_id[mutual.agent_a]
        agent_b = agents_by_id[mutual.agent_b]
        event_type = (
            EventType.MUTUAL_ROMANTIC_INTEREST_FORMED
            if mutual.formed
            else EventType.MUTUAL_ROMANTIC_INTEREST_ENDED
        )
        self._emit(
            event_type,
            agent_ids=[agent_a.id, agent_b.id],
            location_id=location_id,
            metadata={
                "agent_a_id": agent_a.id,
                "agent_a_name": agent_a.name,
                "agent_b_id": agent_b.id,
                "agent_b_name": agent_b.name,
                "interaction_id": mutual.interaction_id,
            },
            importance=82 if mutual.formed else 64,
        )
        if mutual.formed:
            for agent, related in ((agent_a, agent_b), (agent_b, agent_a)):
                self._apply_mood_change(
                    agent,
                    delta=2.0,
                    cause=MoodCause.MUTUAL_ROMANTIC_INTEREST,
                    source_event_type=event_type,
                    related_agent=related,
                )

    def _emit_relationship_transition(
        self,
        outcome: SocialOutcome,
        first: AgentState,
        second: AgentState,
        location_id: str | None,
    ) -> None:
        transition = outcome.transition
        if transition is None:
            return
        event_types = {
            (RelationshipState.NEUTRAL, RelationshipState.FRIEND): (
                EventType.FRIENDSHIP_FORMED
            ),
            (RelationshipState.FRIEND, RelationshipState.NEUTRAL): (
                EventType.FRIENDSHIP_ENDED
            ),
            (RelationshipState.NEUTRAL, RelationshipState.RIVAL): (
                EventType.RIVALRY_FORMED
            ),
            (RelationshipState.RIVAL, RelationshipState.NEUTRAL): (
                EventType.RIVALRY_ENDED
            ),
        }
        event_type = event_types.get(
            (transition.previous_state, transition.current_state)
        )
        if event_type is None:
            return
        relationship = self.social_system.relationship_between(first.id, second.id)
        relationship_age = (
            transition.changed_at - relationship.first_interaction_at
            if relationship.first_interaction_at is not None
            else None
        )
        previous_state_duration = (
            transition.changed_at - transition.previous_state_changed_at
            if transition.previous_state_changed_at is not None
            else None
        )
        evidence = transition.evidence
        self._emit(
            event_type,
            agent_ids=[first.id, second.id],
            location_id=location_id,
            metadata={
                "initiator_name": first.name,
                "partner_name": second.name,
                "previous_state": transition.previous_state.value,
                "current_state": transition.current_state.value,
                "world_timestamp": transition.changed_at,
                "affinity": relationship.affinity,
                "interaction_count": relationship.interaction_count,
                "relationship_age_minutes": relationship_age,
                "previous_state_duration_minutes": previous_state_duration,
                "evidence_observations": evidence.observation_count,
                "evidence_positive": evidence.positive_count,
                "evidence_neutral": evidence.neutral_count,
                "evidence_negative": evidence.negative_count,
                "evidence_net_affinity_delta": evidence.net_affinity_delta,
            },
            importance=78,
        )
        stimulus = stimulus_for_event(event_type, self.mood_parameters)
        if stimulus is not None:
            cause, delta = stimulus
            self._apply_mood_change(
                first,
                delta=delta,
                cause=cause,
                source_event_type=event_type,
                related_agent=second,
            )
            self._apply_mood_change(
                second,
                delta=delta,
                cause=cause,
                source_event_type=event_type,
                related_agent=first,
            )

    def _emit_romantic_relationship_outcome(
        self,
        outcome: RomanticRelationshipOutcome,
        first: AgentState,
        second: AgentState,
        location_id: str | None,
    ) -> None:
        transition = outcome.transition
        if transition is None:
            return
        started = transition.current_state == RomanticRelationshipState.DATING
        event_type = (
            EventType.ROMANTIC_RELATIONSHIP_STARTED
            if started
            else EventType.ROMANTIC_RELATIONSHIP_ENDED
        )
        agents_by_id = {first.id: first, second.id: second}
        agent_a = agents_by_id[outcome.relationship.agent_a]
        agent_b = agents_by_id[outcome.relationship.agent_b]
        evidence = transition.evidence
        self._emit(
            event_type,
            agent_ids=[agent_a.id, agent_b.id],
            location_id=location_id,
            metadata={
                "agent_a_id": agent_a.id,
                "agent_a_name": agent_a.name,
                "agent_b_id": agent_b.id,
                "agent_b_name": agent_b.name,
                "attraction_a_to_b": transition.attraction_a_to_b,
                "attraction_b_to_a": transition.attraction_b_to_a,
                "affinity": transition.affinity,
                "mutual_interest_duration_minutes": (
                    transition.mutual_interest_duration_minutes
                ),
                "relationship_duration_minutes": (
                    transition.relationship_duration_minutes
                ),
                "stability_before": transition.stability_before,
                "stability_after": transition.stability_after,
                "quality_target": transition.quality_target,
                "evidence_observations": evidence.observation_count,
                "evidence_positive": evidence.positive_count,
                "evidence_neutral": evidence.neutral_count,
                "evidence_negative": evidence.negative_count,
                "evidence_net_affinity_delta": evidence.net_affinity_delta,
                "reason": transition.reason.value,
                "interaction_id": transition.interaction_id,
            },
            importance=86 if started else 84,
        )
        memory_type = (
            SocialMemoryType.ROMANTIC_RELATIONSHIP_STARTED
            if started
            else SocialMemoryType.ROMANTIC_RELATIONSHIP_ENDED
        )
        self.social_system.remember_romantic_transition(
            agent_a,
            agent_b,
            event_type=memory_type,
            interaction_id=transition.interaction_id,
            world_minutes=transition.changed_at,
            significance=82 if started else 92,
        )
        stimulus = stimulus_for_event(event_type, self.mood_parameters)
        if stimulus is not None:
            cause, delta = stimulus
            self._apply_mood_change(
                agent_a,
                delta=delta,
                cause=cause,
                source_event_type=event_type,
                related_agent=agent_b,
            )
            self._apply_mood_change(
                agent_b,
                delta=delta,
                cause=cause,
                source_event_type=event_type,
                related_agent=agent_a,
            )

    def _begin_target_action_execution(
        self, agent: AgentState, world_minutes: float
    ) -> None:
        if agent.current_action != ActionType.WORK:
            agent.activity = (
                "Dormindo"
                if agent.current_action == ActionType.SLEEP
                else "Comprando comida"
            )
            self._emit_action_events(
                agent,
                self.action_executor.begin_execution(agent, world_minutes),
            )
            return

        work_day = agent.current_work_day
        if work_day is None:
            self._begin_wander(agent, world_minutes)
            return
        start = self.employment_service.shift_start_total(agent, work_day)
        end = self.employment_service.shift_end_total(agent, work_day)
        if world_minutes >= end:
            self._begin_wander(agent, world_minutes)
            return
        if world_minutes < start:
            self.action_executor.wait_for_start(agent)
            agent.activity = "Aguardando o expediente"
            return
        duration = end - world_minutes
        agent.activity = "Trabalhando"
        self._emit_action_events(
            agent,
            self.action_executor.begin_execution(
                agent, world_minutes, duration_minutes=duration
            ),
        )

    def _advance_waiting_worker(
        self, agent: AgentState, interval_end: float
    ) -> None:
        work_day = agent.current_work_day
        if work_day is None:
            self._begin_wander(agent, interval_end)
            return
        start = self.employment_service.shift_start_total(agent, work_day)
        end = self.employment_service.shift_end_total(agent, work_day)
        if interval_end >= end:
            self._begin_wander(agent, interval_end)
            return
        if interval_end >= start:
            agent.activity = "Trabalhando"
            self._emit_action_events(
                agent,
                self.action_executor.begin_execution(
                    agent, start, duration_minutes=end - start
                ),
            )

    def _emit_work_commute(self, agent: AgentState) -> None:
        self._emit(
            EventType.WORK_COMMUTE_STARTED,
            agent=agent,
            location_id=agent.workplace_id,
            metadata={
                "agent_name": agent.name,
                "profession": agent.profession,
                "work_day": agent.current_work_day,
                "workplace_id": agent.workplace_id,
                "workplace_name": self._location_by_id(agent.workplace_id).name,
                "work_start_minute": agent.work_start_minute,
                "work_end_minute": agent.work_end_minute,
                "salary_cents": agent.salary_cents,
            },
            importance=32,
        )

    def _advance_wander(self, agent: AgentState, real_seconds: float) -> None:
        if not self._move_toward_target(agent, real_seconds):
            return
        self._emit_arrival(agent)
        self._begin_wander(agent, self.clock.total_minutes)

    @staticmethod
    def _move_toward_target(agent: AgentState, real_seconds: float) -> bool:
        dx = agent.target_x - agent.x
        dy = agent.target_y - agent.y
        distance = math.hypot(dx, dy)
        movement = agent.speed * real_seconds
        if distance > movement and distance > 0:
            agent.x += dx / distance * movement
            agent.y += dy / distance * movement
            return False

        agent.x = agent.target_x
        agent.y = agent.target_y
        return True

    def _emit_arrival(self, agent: AgentState) -> None:
        arrived_location_id = agent.destination_id
        if arrived_location_id is None:
            return
        location_name = self._location_by_id(arrived_location_id).name
        self._emit(
            EventType.AGENT_MOVED,
            agent=agent,
            location_id=arrived_location_id,
            metadata={"agent_name": agent.name, "location_name": location_name},
            importance=24,
        )

    def _begin_wander(self, agent: AgentState, world_minutes: float) -> None:
        self.action_executor.begin_wander(agent, world_minutes)
        self._migrate_employment(agent)
        self._assign_wander_destination(agent, increment_journey=True)

    def _migrate_employment(self, agent: AgentState) -> bool:
        return migrate_employment(agent, self._employment_assignments)

    def _validate_employment_locations(self) -> None:
        locations = {location.id: location for location in self.locations}
        for job in self._employment_assignments.values():
            location = locations.get(job.workplace_id)
            if location is None or LocationFunction.WORKPLACE not in location.functions:
                raise ValueError(f"invalid workplace configured for {job.id}")

    def _assign_wander_destination(
        self, agent: AgentState, *, increment_journey: bool
    ) -> None:
        if increment_journey:
            agent.journey_index += 1
        location, agent.target_x, agent.target_y = choose_destination(
            self.locations, self.seed, agent
        )
        agent.destination_id = location.id
        agent.activity = f"Indo para {location.name}"
        self._emit_destination(agent)

    def _emit_action_events(
        self, agent: AgentState, action_events: list[ActionEvent]
    ) -> None:
        for action_event in action_events:
            self._emit(
                action_event.event_type,
                agent=agent,
                location_id=agent.destination_id,
                metadata=action_event.metadata,
                importance=action_event.importance,
            )
            stimulus = stimulus_for_event(
                action_event.event_type,
                self.mood_parameters,
            )
            if stimulus is not None:
                cause, delta = stimulus
                self._apply_mood_change(
                    agent,
                    delta=delta,
                    cause=cause,
                    source_event_type=action_event.event_type,
                )
            self._record_goal_event(agent, action_event.event_type)

    def _emit_economy_events(
        self, agent: AgentState, economy_events: list[EconomyEvent]
    ) -> None:
        for economy_event in economy_events:
            self._emit(
                economy_event.event_type,
                agent=agent,
                location_id=agent.home_id,
                metadata=economy_event.metadata,
                importance=economy_event.importance,
            )

    def _advance_personal_goals(
        self,
        *,
        elapsed_minutes: float,
        world_minutes: float,
    ) -> None:
        relationships = self.social_system.relationship_snapshots()
        for agent in self.agents:
            transition = self.goal_system.advance(
                agent,
                relationships,
                world_minutes=world_minutes,
                elapsed_minutes=elapsed_minutes,
            )
            if transition is not None:
                self._emit_goal_transition(agent, transition)

    def _record_goal_event(
        self,
        agent: AgentState,
        event_type: EventType,
        *,
        related_agent_id: str | None = None,
    ) -> None:
        transition = self.goal_system.record_event(
            agent,
            event_type,
            world_minutes=self.clock.total_minutes,
            related_agent_id=related_agent_id,
        )
        if transition is not None:
            self._emit_goal_transition(agent, transition)

    def _emit_goal_transition(
        self,
        agent: AgentState,
        transition: GoalTransition,
    ) -> None:
        goal = transition.goal
        self._emit(
            transition.event_type,
            agent=agent,
            location_id=agent.destination_id,
            metadata={
                "agent_name": agent.name,
                "goal_id": goal.id,
                "goal_type": goal.type.value,
                "goal_status": goal.status.value,
                "progress": round(goal.progress, 2),
                "target": round(goal.target, 2),
                "started_at": goal.started_at,
                "ended_at": goal.ended_at,
                "duration_minutes": (
                    round(goal.ended_at - goal.started_at, 2)
                    if goal.ended_at is not None
                    else None
                ),
                "end_reason": (
                    goal.end_reason.value if goal.end_reason is not None else None
                ),
            },
            importance={
                EventType.GOAL_STARTED: 40,
                EventType.GOAL_COMPLETED: 72,
                EventType.GOAL_ABANDONED: 58,
            }[transition.event_type],
        )
        stimulus = stimulus_for_event(transition.event_type, self.mood_parameters)
        if stimulus is not None:
            cause, delta = stimulus
            self._apply_mood_change(
                agent,
                delta=delta,
                cause=cause,
                source_event_type=transition.event_type,
            )

    def _location_at(self, agent: AgentState) -> Location | None:
        return self._location_containing_point(agent.x, agent.y)

    def _location_containing_point(self, x: float, y: float) -> Location | None:
        return next(
            (
                location
                for location in self.locations
                if self._contains(location, x, y)
            ),
            None,
        )

    def _location_by_id(self, location_id: str) -> Location:
        return next(location for location in self.locations if location.id == location_id)

    def _location_by_function(self, function: LocationFunction) -> Location:
        return next(
            location for location in self.locations if function in location.functions
        )

    @staticmethod
    def _contains(location: Location, x: float, y: float) -> bool:
        return (
            location.x <= x <= location.x + location.width
            and location.y <= y <= location.y + location.height
        )

    def _emit_need_alert(self, agent: AgentState, alert: NeedAlert) -> None:
        self._emit(
            alert.event_type,
            agent=agent,
            metadata={
                "agent_name": agent.name,
                "need": alert.need,
                "previous_value": round(alert.previous_value, 2),
                "current_value": round(alert.current_value, 2),
                "threshold": alert.threshold,
            },
            importance=45,
        )
        stimulus = stimulus_for_event(alert.event_type, self.mood_parameters)
        if stimulus is not None:
            cause, delta = stimulus
            self._apply_mood_change(
                agent,
                delta=delta,
                cause=cause,
                source_event_type=alert.event_type,
            )

    def _apply_mood_change(
        self,
        agent: AgentState,
        *,
        delta: float,
        cause: MoodCause,
        source_event_type: EventType,
        related_agent: AgentState | None = None,
    ) -> None:
        change = apply_mood_stimulus(
            agent,
            delta=delta,
            cause=cause,
            source_event_type=source_event_type,
            world_minutes=self.clock.total_minutes,
            parameters=self.mood_parameters,
        )
        if abs(change.applied_delta) < self.mood_parameters.event_minimum_change:
            return
        metadata: dict[str, str | int | float | bool | None] = {
            "agent_id": agent.id,
            "agent_name": agent.name,
            "previous_mood": round(change.previous_mood, 2),
            "requested_delta": round(change.requested_delta, 2),
            "applied_delta": round(change.applied_delta, 2),
            "current_mood": round(change.current_mood, 2),
            "cause": change.cause.value,
            "source_event_type": change.source_event_type.value,
            "world_timestamp": change.world_timestamp,
        }
        agent_ids = [agent.id]
        if related_agent is not None:
            agent_ids.append(related_agent.id)
            metadata["related_agent_id"] = related_agent.id
            metadata["related_agent_name"] = related_agent.name
        self._emit(
            EventType.MOOD_CHANGED,
            agent_ids=agent_ids,
            location_id=agent.destination_id,
            metadata=metadata,
            importance=min(80, round(35 + abs(change.applied_delta) * 3)),
        )

    async def _run(self) -> None:
        last_tick = time.monotonic()
        try:
            while True:
                await asyncio.sleep(self.settings.tick_seconds)
                now = time.monotonic()
                elapsed = min(now - last_tick, self.settings.tick_seconds * 3)
                last_tick = now
                await self.step(elapsed)
                self.monitor.tick_succeeded()
        except asyncio.CancelledError as exc:
            if self.monitor.running:
                self.monitor.record_error(exc, fatal=True)
                logging.getLogger(__name__).exception("Simulation task unexpectedly cancelled")
            raise
        except Exception as exc:
            self.monitor.record_error(exc, fatal=True)
            logging.getLogger(__name__).exception("Simulation failed; process restart required")

    async def _save(self) -> None:
        started = time.monotonic()
        persistence = asyncio.create_task(self._persist())
        try:
            try:
                await asyncio.shield(persistence)
            except asyncio.CancelledError:
                # to_thread cannot cancel SQLite work; drain it before closing the repository.
                await persistence
                self.monitor.save_succeeded(time.monotonic() - started)
                raise
        except Exception as exc:
            self.monitor.record_error(exc, fatal=True, persistence=True)
            logging.getLogger(__name__).exception("Simulation persistence failed")
            raise
        self.monitor.save_succeeded(time.monotonic() - started)

    async def _persist(self) -> None:
        pending_events = list(self._unpersisted_events)
        await asyncio.to_thread(
            self.repository.save,
            seed=self.seed,
            total_minutes=self.clock.total_minutes,
            event_sequence=self.event_factory.sequence,
            agents=[agent.model_copy(deep=True) for agent in self.agents],
            new_events=pending_events,
            relationships=self.social_system.relationship_snapshots(),
            romantic_interests=self.romantic_system.snapshots(),
            romantic_relationships=(
                self.romantic_relationship_system.snapshots()
            ),
            active_social_interactions=(
                self.social_system.interaction_snapshots()
            ),
            event_scoring_state=self.event_scoring_system.state(),
        )
        if pending_events:
            persisted_ids = {event.id for event in pending_events}
            self._unpersisted_events = [
                event for event in self._unpersisted_events if event.id not in persisted_ids
            ]

    def _broadcast(self, snapshot: WorldSnapshot) -> None:
        envelope = WebSocketEnvelope(type="world_update", data=snapshot)
        for queue in self._subscribers:
            if queue.full():
                with suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            queue.put_nowait(envelope)
