import asyncio
import math
import time
from collections import deque
from contextlib import suppress

from ai_aquarium.clock import WorldClock
from ai_aquarium.config import Settings
from ai_aquarium.domain import (
    AgentState,
    EventType,
    WebSocketEnvelope,
    WorldEvent,
    WorldSnapshot,
)
from ai_aquarium.events import EventFactory
from ai_aquarium.needs import NeedAlert, advance_agent_needs
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.world import (
    MAP_HEIGHT,
    MAP_WIDTH,
    choose_destination,
    create_agents,
    create_locations,
)


class SimulationEngine:
    """Authoritative application service for the running simulation."""

    def __init__(self, settings: Settings, repository: WorldRepository) -> None:
        self.settings = settings
        self.repository = repository
        self.locations = create_locations()
        persisted = repository.load(settings.recent_event_limit)
        if persisted is None:
            self.seed = settings.seed
            self.clock = WorldClock()
            self.agents = create_agents(self.seed, self.locations)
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

    async def step(self, real_seconds: float) -> WorldSnapshot:
        async with self._lock:
            simulated_minutes = real_seconds * self.settings.minutes_per_real_second
            self.clock.advance(real_seconds, self.settings.minutes_per_real_second)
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
                self._move_agent(agent, real_seconds)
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

    def _move_agent(self, agent: AgentState, real_seconds: float) -> None:
        dx = agent.target_x - agent.x
        dy = agent.target_y - agent.y
        distance = math.hypot(dx, dy)
        movement = agent.speed * real_seconds
        if distance > movement and distance > 0:
            agent.x += dx / distance * movement
            agent.y += dy / distance * movement
            return

        agent.x = agent.target_x
        agent.y = agent.target_y
        arrived_location_id = agent.destination_id
        location_name = next(
            location.name for location in self.locations if location.id == arrived_location_id
        )
        self._emit(
            EventType.AGENT_MOVED,
            agent=agent,
            location_id=arrived_location_id,
            metadata={"agent_name": agent.name, "location_name": location_name},
            importance=24,
        )
        agent.journey_index += 1
        location, agent.target_x, agent.target_y = choose_destination(
            self.locations, self.seed, agent
        )
        agent.destination_id = location.id
        agent.activity = f"Indo para {location.name}"
        self._emit_destination(agent)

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
