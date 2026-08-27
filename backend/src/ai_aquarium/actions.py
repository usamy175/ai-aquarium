from dataclasses import dataclass
from typing import Protocol

from ai_aquarium.domain import ActionStatus, ActionType, AgentState, EventType
from ai_aquarium.needs import recover_energy, recover_hunger


class ActionConflictError(RuntimeError):
    """Raised when two incompatible actions would overlap."""


class FoodAccess(Protocol):
    """Temporary seam that a future resource/economy system can replace."""

    def can_eat(self, agent: AgentState) -> bool: ...


class UnlimitedFoodAccess:
    """Milestone 2 adapter: food is available without inventory or money."""

    def can_eat(self, agent: AgentState) -> bool:
        return True


@dataclass(frozen=True)
class ActionSpec:
    duration_minutes: float
    hunger_recovery: float = 0.0
    energy_recovery: float = 0.0
    started_event: EventType | None = None
    finished_events: tuple[EventType, ...] = ()


ACTION_SPECS: dict[ActionType, ActionSpec] = {
    ActionType.EAT: ActionSpec(
        duration_minutes=20,
        hunger_recovery=70,
        started_event=EventType.EATING_STARTED,
        finished_events=(EventType.AGENT_ATE, EventType.EATING_FINISHED),
    ),
    ActionType.REST: ActionSpec(
        duration_minutes=60,
        energy_recovery=25,
        started_event=EventType.REST_STARTED,
        finished_events=(EventType.REST_FINISHED,),
    ),
    ActionType.SLEEP: ActionSpec(
        duration_minutes=420,
        energy_recovery=90,
        started_event=EventType.SLEEP_STARTED,
        finished_events=(EventType.SLEEP_FINISHED,),
    ),
}


@dataclass(frozen=True)
class ActionEvent:
    event_type: EventType
    metadata: dict[str, str | int | float | bool | None]
    importance: int = 35


@dataclass(frozen=True)
class ActionUpdate:
    events: list[ActionEvent]
    completed: bool


class ActionExecutor:
    """Owns action lifecycle and effects; it does not select actions."""

    def __init__(self, food_access: FoodAccess | None = None) -> None:
        self.food_access = food_access or UnlimitedFoodAccess()

    def is_available(self, agent: AgentState, action: ActionType) -> bool:
        return action != ActionType.EAT or self.food_access.can_eat(agent)

    def begin(
        self,
        agent: AgentState,
        action: ActionType,
        world_minutes: float,
        *,
        requires_travel: bool = False,
    ) -> list[ActionEvent]:
        if agent.current_action != ActionType.WANDER:
            raise ActionConflictError(
                f"{agent.id} cannot start {action.value} while {agent.current_action.value}"
            )
        if action == ActionType.WANDER:
            self.begin_wander(agent, world_minutes)
            return []
        if not self.is_available(agent, action):
            return []

        spec = ACTION_SPECS[action]
        agent.current_action = action
        agent.action_status = (
            ActionStatus.MOVING_TO_TARGET
            if requires_travel
            else ActionStatus.IN_PROGRESS
        )
        agent.action_started_at = world_minutes
        agent.action_execution_started_at = None if requires_travel else world_minutes
        agent.action_duration_minutes = spec.duration_minutes
        agent.action_progress = 0.0
        if requires_travel:
            return []
        return self._started_events(agent, spec)

    def begin_execution(
        self, agent: AgentState, world_minutes: float
    ) -> list[ActionEvent]:
        if agent.current_action not in ACTION_SPECS:
            raise ActionConflictError("only timed actions have an execution phase")
        if agent.action_status != ActionStatus.MOVING_TO_TARGET:
            raise ActionConflictError("action is not waiting for its target")
        spec = ACTION_SPECS[agent.current_action]
        agent.action_status = ActionStatus.IN_PROGRESS
        agent.action_execution_started_at = world_minutes
        agent.action_duration_minutes = spec.duration_minutes
        agent.action_progress = 0.0
        return self._started_events(agent, spec)

    def advance(
        self,
        agent: AgentState,
        interval_start: float,
        interval_end: float,
    ) -> ActionUpdate:
        if agent.current_action not in ACTION_SPECS:
            return ActionUpdate(events=[], completed=False)
        if agent.action_status != ActionStatus.IN_PROGRESS:
            return ActionUpdate(events=[], completed=False)
        execution_start = agent.action_execution_started_at
        if execution_start is None:
            raise ActionConflictError("in-progress action has no execution timestamp")

        spec = ACTION_SPECS[agent.current_action]
        action_end = execution_start + spec.duration_minutes
        active_start = max(interval_start, execution_start)
        active_end = min(interval_end, action_end)
        active_minutes = max(0.0, active_end - active_start)
        if active_minutes > 0:
            recover_hunger(
                agent,
                spec.hunger_recovery * active_minutes / spec.duration_minutes,
            )
            recover_energy(
                agent,
                spec.energy_recovery * active_minutes / spec.duration_minutes,
            )

        elapsed = max(0.0, min(interval_end, action_end) - execution_start)
        agent.action_progress = min(1.0, elapsed / spec.duration_minutes)
        if interval_end < action_end:
            return ActionUpdate(events=[], completed=False)

        events = [
            ActionEvent(
                event_type=event_type,
                metadata={
                    "action": agent.current_action.value,
                    "agent_name": agent.name,
                    "hunger": round(agent.hunger, 2),
                    "energy": round(agent.energy, 2),
                    "duration_minutes": spec.duration_minutes,
                },
                importance=40,
            )
            for event_type in spec.finished_events
        ]
        return ActionUpdate(events=events, completed=True)

    def begin_wander(self, agent: AgentState, world_minutes: float) -> None:
        agent.current_action = ActionType.WANDER
        agent.action_status = ActionStatus.MOVING_TO_TARGET
        agent.action_started_at = world_minutes
        agent.action_execution_started_at = None
        agent.action_duration_minutes = None
        agent.action_progress = 0.0

    def normalize_persisted_state(
        self, agent: AgentState, world_minutes: float
    ) -> bool:
        """Repair impossible legacy/partial action state; return True when reset."""

        if agent.current_action == ActionType.WANDER:
            self.begin_wander(agent, agent.action_started_at or world_minutes)
            return False
        spec = ACTION_SPECS[agent.current_action]
        agent.action_duration_minutes = spec.duration_minutes
        if agent.action_status == ActionStatus.MOVING_TO_TARGET:
            if agent.current_action == ActionType.SLEEP:
                agent.action_execution_started_at = None
                agent.action_progress = 0.0
                return False
            self.begin_wander(agent, world_minutes)
            return True
        if agent.action_execution_started_at is None:
            agent.action_execution_started_at = agent.action_started_at
        elapsed = max(0.0, world_minutes - agent.action_execution_started_at)
        agent.action_progress = min(1.0, elapsed / spec.duration_minutes)
        if agent.action_progress >= 1:
            self.begin_wander(agent, world_minutes)
            return True
        return False

    @staticmethod
    def _started_events(agent: AgentState, spec: ActionSpec) -> list[ActionEvent]:
        if spec.started_event is None:
            return []
        return [
            ActionEvent(
                event_type=spec.started_event,
                metadata={
                    "action": agent.current_action.value,
                    "agent_name": agent.name,
                    "duration_minutes": spec.duration_minutes,
                    "hunger": round(agent.hunger, 2),
                    "energy": round(agent.energy, 2),
                },
                importance=35,
            )
        ]
