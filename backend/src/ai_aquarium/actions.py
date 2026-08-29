from dataclasses import dataclass

from ai_aquarium.domain import ActionStatus, ActionType, AgentState, EventType
from ai_aquarium.economy import sleep_comfort_multiplier
from ai_aquarium.employment import EmploymentService, SalaryPayment
from ai_aquarium.needs import recover_energy, recover_hunger
from ai_aquarium.resources import AgentResourceService, ResourceTransaction


class ActionConflictError(RuntimeError):
    """Raised when two incompatible actions would overlap."""


@dataclass(frozen=True)
class ActionSpec:
    duration_minutes: float
    hunger_recovery: float = 0.0
    energy_recovery: float = 0.0
    started_event: EventType | None = None
    finished_events: tuple[EventType, ...] = ()


ACTION_SPECS: dict[ActionType, ActionSpec] = {
    ActionType.WORK: ActionSpec(
        duration_minutes=8 * 60,
        started_event=EventType.WORK_STARTED,
        finished_events=(EventType.WORK_FINISHED,),
    ),
    ActionType.BUY_FOOD: ActionSpec(
        duration_minutes=10,
        started_event=EventType.FOOD_PURCHASE_STARTED,
    ),
    ActionType.EAT: ActionSpec(
        duration_minutes=20,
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

    def __init__(
        self, resources: AgentResourceService, employment: EmploymentService
    ) -> None:
        self.resources = resources
        self.employment = employment

    def is_available(self, agent: AgentState, action: ActionType) -> bool:
        if action == ActionType.EAT:
            return self.resources.can_eat(agent)
        if action == ActionType.BUY_FOOD:
            return self.resources.can_buy_food(agent)
        return True

    def begin(
        self,
        agent: AgentState,
        action: ActionType,
        world_minutes: float,
        *,
        requires_travel: bool = False,
        duration_minutes: float | None = None,
    ) -> list[ActionEvent]:
        if agent.current_action != ActionType.WANDER:
            raise ActionConflictError(
                f"{agent.id} cannot start {action.value} while {agent.current_action.value}"
            )
        if action == ActionType.WANDER:
            self.begin_wander(agent, world_minutes)
            return []
        if not self.is_available(agent, action):
            if action == ActionType.BUY_FOOD:
                return [self._purchase_failed_event(agent)]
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
        agent.action_duration_minutes = duration_minutes or self._duration_for(agent, spec)
        agent.action_progress = 0.0
        agent.action_effect_applied = False
        if requires_travel:
            return []
        return self._started_events(agent, spec)

    def begin_execution(
        self,
        agent: AgentState,
        world_minutes: float,
        *,
        duration_minutes: float | None = None,
    ) -> list[ActionEvent]:
        if agent.current_action not in ACTION_SPECS:
            raise ActionConflictError("only timed actions have an execution phase")
        if agent.action_status not in {
            ActionStatus.MOVING_TO_TARGET,
            ActionStatus.WAITING_TO_START,
        }:
            raise ActionConflictError("action is not waiting for its target")
        spec = ACTION_SPECS[agent.current_action]
        agent.action_status = ActionStatus.IN_PROGRESS
        agent.action_execution_started_at = world_minutes
        agent.action_duration_minutes = duration_minutes or self._duration_for(agent, spec)
        agent.action_progress = 0.0
        return self._started_events(agent, spec)

    @staticmethod
    def wait_for_start(agent: AgentState) -> None:
        if agent.current_action != ActionType.WORK:
            raise ActionConflictError("only WORK can wait for a scheduled start")
        agent.action_status = ActionStatus.WAITING_TO_START
        agent.action_execution_started_at = None
        agent.action_progress = 0.0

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
        duration = agent.action_duration_minutes or self._duration_for(agent, spec)
        action_end = execution_start + duration
        active_start = max(interval_start, execution_start)
        active_end = min(interval_end, action_end)
        active_minutes = max(0.0, active_end - active_start)
        if active_minutes > 0:
            hunger_recovery = spec.hunger_recovery
            if agent.current_action == ActionType.EAT:
                hunger_recovery = self.resources.policy.hunger_recovery_per_unit
            recover_hunger(
                agent,
                hunger_recovery * active_minutes / duration,
            )
            energy_recovery = spec.energy_recovery
            if agent.current_action == ActionType.SLEEP:
                energy_recovery *= sleep_comfort_multiplier(agent.housing_comfort)
            recover_energy(agent, energy_recovery * active_minutes / duration)

        elapsed = max(0.0, min(interval_end, action_end) - execution_start)
        agent.action_progress = min(1.0, elapsed / duration)
        if interval_end < action_end:
            return ActionUpdate(events=[], completed=False)

        if agent.action_effect_applied:
            return ActionUpdate(events=[], completed=True)

        resource_events = self._apply_completion_effect(agent)
        agent.action_effect_applied = True
        finished_metadata: dict[str, str | int | float | bool | None] = {
            "action": agent.current_action.value,
            "agent_name": agent.name,
            "hunger": round(agent.hunger, 2),
            "energy": round(agent.energy, 2),
            "duration_minutes": duration,
            "work_day": agent.current_work_day,
        }
        if agent.current_action == ActionType.WORK:
            finished_metadata.update(
                {
                    "profession": agent.profession,
                    "workplace_id": agent.workplace_id,
                    "work_start_minute": agent.work_start_minute,
                    "work_end_minute": agent.work_end_minute,
                    "salary_cents": agent.salary_cents,
                }
            )
        finished_events = [
            ActionEvent(
                event_type=event_type,
                metadata=finished_metadata,
                importance=40,
            )
            for event_type in spec.finished_events
        ]
        events = (
            finished_events + resource_events
            if agent.current_action == ActionType.WORK
            else resource_events + finished_events
        )
        return ActionUpdate(events=events, completed=True)

    def begin_wander(self, agent: AgentState, world_minutes: float) -> None:
        agent.current_action = ActionType.WANDER
        agent.action_status = ActionStatus.MOVING_TO_TARGET
        agent.action_started_at = world_minutes
        agent.action_execution_started_at = None
        agent.action_duration_minutes = None
        agent.action_progress = 0.0
        agent.action_effect_applied = False
        agent.current_work_day = None
        agent.social_partner_id = None
        agent.social_interaction_id = None

    def normalize_persisted_state(
        self, agent: AgentState, world_minutes: float
    ) -> bool:
        """Repair impossible legacy/partial action state; return True when reset."""

        if agent.current_action == ActionType.WANDER:
            self.begin_wander(agent, agent.action_started_at or world_minutes)
            return False
        if agent.current_action == ActionType.WORK and (
            agent.current_work_day is None
            or agent.last_paid_work_day >= agent.current_work_day
        ):
            self.begin_wander(agent, world_minutes)
            return True
        if (
            agent.current_action == ActionType.EAT
            and not agent.action_effect_applied
            and not self.resources.can_eat(agent)
        ):
            self.begin_wander(agent, world_minutes)
            return True
        spec = ACTION_SPECS[agent.current_action]
        if agent.current_action != ActionType.WORK:
            agent.action_duration_minutes = spec.duration_minutes
        elif agent.action_duration_minutes is None:
            agent.action_duration_minutes = self._duration_for(agent, spec)
        if agent.action_status in {
            ActionStatus.MOVING_TO_TARGET,
            ActionStatus.WAITING_TO_START,
        }:
            if agent.current_action in {
                ActionType.SLEEP,
                ActionType.BUY_FOOD,
                ActionType.WORK,
            }:
                agent.action_execution_started_at = None
                agent.action_progress = 0.0
                return False
            self.begin_wander(agent, world_minutes)
            return True
        if agent.action_execution_started_at is None:
            agent.action_execution_started_at = agent.action_started_at
        duration = agent.action_duration_minutes or self._duration_for(agent, spec)
        elapsed = max(0.0, world_minutes - agent.action_execution_started_at)
        agent.action_progress = min(1.0, elapsed / duration)
        if agent.action_progress >= 1 and agent.action_effect_applied:
            self.begin_wander(agent, world_minutes)
            return True
        return False

    @staticmethod
    def _resource_metadata(
        agent: AgentState, transaction: ResourceTransaction
    ) -> dict[str, str | int | float | bool | None]:
        return {
            "action": agent.current_action.value,
            "agent_name": agent.name,
            "money_before_cents": transaction.money_before_cents,
            "money_after_cents": transaction.money_after_cents,
            "food_before": transaction.food_before,
            "food_after": transaction.food_after,
            "quantity": transaction.quantity,
            "total_price_cents": transaction.total_price_cents,
        }

    def _apply_completion_effect(self, agent: AgentState) -> list[ActionEvent]:
        if agent.current_action == ActionType.EAT:
            transaction = self.resources.consume_food(agent)
            if not transaction.applied:
                raise ActionConflictError("EAT completed without an available food unit")
            metadata = self._resource_metadata(agent, transaction)
            events = [
                ActionEvent(EventType.FOOD_CONSUMED, metadata, importance=42)
            ]
            if transaction.food_became_low:
                events.append(ActionEvent(EventType.FOOD_LOW, metadata, importance=38))
            return events
        if agent.current_action == ActionType.BUY_FOOD:
            transaction = self.resources.buy_food(agent)
            metadata = self._resource_metadata(agent, transaction)
            if not transaction.applied:
                return [
                    ActionEvent(
                        EventType.FOOD_PURCHASE_FAILED, metadata, importance=45
                    )
                ]
            events = [ActionEvent(EventType.FOOD_PURCHASED, metadata, importance=48)]
            if transaction.money_became_low:
                events.append(ActionEvent(EventType.MONEY_LOW, metadata, importance=40))
            return events
        if agent.current_action == ActionType.WORK:
            payment = self.employment.pay_salary(agent)
            if not payment.applied:
                return []
            return [self._salary_event(agent, payment)]
        return []

    @staticmethod
    def _salary_event(agent: AgentState, payment: SalaryPayment) -> ActionEvent:
        return ActionEvent(
            EventType.SALARY_RECEIVED,
            {
                "action": ActionType.WORK.value,
                "agent_name": agent.name,
                "profession": agent.profession,
                "workplace_id": agent.workplace_id,
                "work_start_minute": agent.work_start_minute,
                "work_end_minute": agent.work_end_minute,
                "work_day": payment.work_day,
                "money_before_cents": payment.money_before_cents,
                "salary_cents": payment.salary_cents,
                "money_after_cents": payment.money_after_cents,
                "duration_minutes": agent.action_duration_minutes,
            },
            importance=52,
        )

    def _purchase_failed_event(self, agent: AgentState) -> ActionEvent:
        price = self.resources.policy.package_price_cents
        return ActionEvent(
            EventType.FOOD_PURCHASE_FAILED,
            {
                "action": ActionType.BUY_FOOD.value,
                "agent_name": agent.name,
                "money_before_cents": agent.money_cents,
                "money_after_cents": agent.money_cents,
                "food_before": agent.food_units,
                "food_after": agent.food_units,
                "quantity": 0,
                "total_price_cents": price,
            },
            importance=45,
        )

    def _started_events(self, agent: AgentState, spec: ActionSpec) -> list[ActionEvent]:
        if spec.started_event is None:
            return []
        metadata: dict[str, str | int | float | bool | None] = {
            "action": agent.current_action.value,
            "agent_name": agent.name,
            "duration_minutes": (
                agent.action_duration_minutes or spec.duration_minutes
            ),
            "hunger": round(agent.hunger, 2),
            "energy": round(agent.energy, 2),
        }
        if agent.current_action == ActionType.BUY_FOOD:
            metadata.update(
                {
                    "quantity": self.resources.policy.purchase_units,
                    "total_price_cents": self.resources.policy.package_price_cents,
                    "money_before_cents": agent.money_cents,
                    "food_before": agent.food_units,
                }
            )
        if agent.current_action == ActionType.WORK:
            metadata.update(
                {
                    "profession": agent.profession,
                    "workplace_id": agent.workplace_id,
                    "work_day": agent.current_work_day,
                    "salary_cents": agent.salary_cents,
                }
            )
        return [
            ActionEvent(
                event_type=spec.started_event,
                metadata=metadata,
                importance=35,
            )
        ]

    @staticmethod
    def _duration_for(agent: AgentState, spec: ActionSpec) -> float:
        if agent.current_action == ActionType.WORK:
            return float(agent.work_end_minute - agent.work_start_minute)
        return spec.duration_minutes
