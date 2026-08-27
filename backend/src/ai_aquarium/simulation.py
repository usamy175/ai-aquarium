import asyncio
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
    LocationKind,
    WebSocketEnvelope,
    WorldEvent,
    WorldSnapshot,
)
from ai_aquarium.employment import EmploymentService, WorkPolicy
from ai_aquarium.events import EventFactory
from ai_aquarium.needs import NeedAlert, advance_agent_needs
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.resources import AgentResourceService, FoodMarketPolicy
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
        self.decision_engine = UtilityDecisionEngine()
        persisted = repository.load(settings.recent_event_limit)
        if persisted is None:
            self.seed = settings.seed
            self.clock = WorldClock()
            self.agents = create_agents(
                self.seed,
                self.locations,
                initial_money_cents=settings.initial_agent_money_cents,
                initial_food_units=settings.initial_agent_food_units,
                work_start_minute=settings.work_start_minute,
                work_end_minute=settings.work_end_minute,
                work_salary_cents=settings.work_salary_cents,
            )
            self.events: deque[WorldEvent] = deque(maxlen=settings.recent_event_limit)
            self.event_factory = EventFactory()
            self._unpersisted_events: list[WorldEvent] = []
            self._emit(EventType.WORLD_STARTED, importance=55)
            for agent in self.agents:
                self._emit_destination(agent)
        else:
            self.seed = persisted.seed
            self.clock = WorldClock(persisted.total_minutes)
            self.agents = persisted.agents
            self.events = deque(persisted.events, maxlen=settings.recent_event_limit)
            self.event_factory = EventFactory(persisted.event_sequence)
            self._unpersisted_events = []
            self._emit(EventType.WORLD_RESUMED, importance=45)

        for agent in self.agents:
            was_reset = self.action_executor.normalize_persisted_state(
                agent, self.clock.total_minutes
            )
            if was_reset:
                self._assign_wander_destination(agent, increment_journey=True)

        self._lock = asyncio.Lock()
        self._subscribers: set[asyncio.Queue[WebSocketEnvelope]] = set()
        self._runner: asyncio.Task[None] | None = None
        self._elapsed_since_save = 0.0

    def _emit(
        self,
        event_type: EventType,
        *,
        agent: AgentState | None = None,
        location_id: str | None = None,
        metadata: dict[str, str | int | float | bool | None] | None = None,
        importance: int = 20,
    ) -> WorldEvent:
        event = self.event_factory.create(
            event_type,
            self.clock.snapshot(),
            agent_ids=[agent.id] if agent else [],
            location_id=location_id,
            metadata=metadata,
            importance=importance,
        )
        self.events.append(event)
        self._unpersisted_events.append(event)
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
            events=list(reversed(self.events)),
        )

    async def start(self) -> None:
        if self._runner is None:
            await self._save()
            self._runner = asyncio.create_task(self._run(), name="ai-aquarium-simulation")

    async def stop(self) -> None:
        if self._runner is not None:
            self._runner.cancel()
            with suppress(asyncio.CancelledError):
                await self._runner
            self._runner = None
        async with self._lock:
            await self._save()
        self.repository.close()

    async def step(self, real_seconds: float) -> WorldSnapshot:
        async with self._lock:
            interval_start = self.clock.total_minutes
            simulated_minutes = real_seconds * self.settings.minutes_per_real_second
            self.clock.advance(real_seconds, self.settings.minutes_per_real_second)
            interval_end = self.clock.total_minutes
            for agent in self.agents:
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
                self._advance_agent_action(
                    agent,
                    real_seconds=real_seconds,
                    interval_start=interval_start,
                    interval_end=interval_end,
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
                decision_seed=self.seed,
            )
            evaluation = self.decision_engine.evaluate(agent, context)
            agent.last_decision = evaluation
            selected_action = evaluation.chosen_action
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
                    self._location_by_kind(LocationKind.MARKET)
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
        self._assign_wander_destination(agent, increment_journey=True)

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

    def _location_at(self, agent: AgentState) -> Location | None:
        return next(
            (
                location
                for location in self.locations
                if self._contains(location, agent.x, agent.y)
            ),
            None,
        )

    def _location_by_id(self, location_id: str) -> Location:
        return next(location for location in self.locations if location.id == location_id)

    def _location_by_kind(self, kind: LocationKind) -> Location:
        return next(location for location in self.locations if location.kind == kind)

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

    async def _run(self) -> None:
        last_tick = time.monotonic()
        while True:
            await asyncio.sleep(self.settings.tick_seconds)
            now = time.monotonic()
            elapsed = min(now - last_tick, self.settings.tick_seconds * 3)
            last_tick = now
            await self.step(elapsed)

    async def _save(self) -> None:
        pending_events = list(self._unpersisted_events)
        await asyncio.to_thread(
            self.repository.save,
            seed=self.seed,
            total_minutes=self.clock.total_minutes,
            event_sequence=self.event_factory.sequence,
            agents=[agent.model_copy(deep=True) for agent in self.agents],
            new_events=pending_events,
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
