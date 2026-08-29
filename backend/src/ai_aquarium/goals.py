import hashlib
import math
from collections.abc import Sequence
from dataclasses import dataclass

from ai_aquarium.domain import (
    AgentState,
    EventType,
    PersonalGoal,
    PersonalGoalEndReason,
    PersonalGoalStatus,
    PersonalGoalType,
    RelationshipState,
    SocialRelationship,
)

GOAL_VERSION = 1
MINUTES_PER_DAY = 24 * 60.0


@dataclass(frozen=True)
class GoalParameters:
    initial_selection_delay_minutes: float = MINUTES_PER_DAY
    replacement_delay_minutes: float = 2 * MINUTES_PER_DAY
    repeat_cooldown_minutes: float = 12 * MINUTES_PER_DAY
    stalled_after_minutes: float = 7 * MINUTES_PER_DAY
    healthy_hunger_max: float = 75.0
    healthy_energy_min: float = 35.0
    financial_reserve_target_days: float = 85.0


@dataclass(frozen=True)
class GoalCandidate:
    type: PersonalGoalType
    score: float


@dataclass(frozen=True)
class GoalTransition:
    event_type: EventType
    goal: PersonalGoal


class PersonalGoalSystem:
    """Owns deterministic medium-term goal selection and measurable progress."""

    def __init__(
        self,
        seed: int,
        parameters: GoalParameters | None = None,
    ) -> None:
        self.seed = seed
        self.parameters = parameters or GoalParameters()

    def advance(
        self,
        agent: AgentState,
        relationships: Sequence[SocialRelationship],
        *,
        world_minutes: float,
        elapsed_minutes: float,
    ) -> GoalTransition | None:
        goal = agent.personal_goal
        if goal is None or goal.status != PersonalGoalStatus.ACTIVE:
            if world_minutes < agent.goal_available_at:
                return None
            previous_type = goal.type if goal is not None else None
            return self._start_goal(
                agent,
                relationships,
                world_minutes=world_minutes,
                previous_type=previous_type,
            )

        updated = self._update_time_progress(
            agent,
            goal,
            world_minutes=world_minutes,
            elapsed_minutes=elapsed_minutes,
        )
        agent.personal_goal = updated
        return self._resolve(agent, world_minutes)

    def record_event(
        self,
        agent: AgentState,
        event_type: EventType,
        *,
        world_minutes: float,
        related_agent_id: str | None = None,
    ) -> GoalTransition | None:
        goal = agent.personal_goal
        if goal is None or goal.status != PersonalGoalStatus.ACTIVE:
            return None

        progress = goal.progress
        tracked = list(goal.tracked_agent_ids)
        if (
            goal.type == PersonalGoalType.WORK_STABILITY
            and event_type == EventType.SALARY_RECEIVED
        ) or (
            goal.type == PersonalGoalType.SOCIAL_CONNECTION
            and event_type == EventType.CONVERSATION_FINISHED
        ):
            progress += 1
        elif (
            goal.type == PersonalGoalType.EXPLORE_SOCIAL_NETWORK
            and event_type == EventType.CONVERSATION_FINISHED
            and related_agent_id is not None
            and related_agent_id not in tracked
        ):
            tracked.append(related_agent_id)
            tracked.sort()
            progress = float(len(tracked))
        else:
            return None

        agent.personal_goal = goal.model_copy(
            update={
                "progress": min(progress, goal.target),
                "tracked_agent_ids": tracked,
                "updated_at": world_minutes,
                "last_progress_at": world_minutes,
            }
        )
        return self._resolve(agent, world_minutes)

    def _start_goal(
        self,
        agent: AgentState,
        relationships: Sequence[SocialRelationship],
        *,
        world_minutes: float,
        previous_type: PersonalGoalType | None,
    ) -> GoalTransition | None:
        candidates = self.candidates(
            agent,
            relationships,
            world_minutes=world_minutes,
            previous_type=previous_type,
        )
        if not candidates:
            future_cooldowns = [
                value
                for value in agent.goal_cooldowns.values()
                if value > world_minutes
            ]
            if future_cooldowns:
                agent.goal_available_at = min(future_cooldowns)
            return None

        chosen = candidates[0]
        for candidate in candidates[1:]:
            if candidate.score > chosen.score:
                chosen = candidate

        selection_count = agent.goal_selection_count + 1
        target = self._target_for(
            agent,
            chosen.type,
            selection_count=selection_count,
        )
        minimum_days, deadline_days = self._duration_days(chosen.type)
        progress = (
            float(agent.money_cents)
            if chosen.type == PersonalGoalType.BUILD_SAVINGS
            else 0.0
        )
        goal = PersonalGoal(
            id=f"goal-{agent.id}-{selection_count:04d}",
            type=chosen.type,
            started_at=world_minutes,
            updated_at=world_minutes,
            minimum_duration_until=world_minutes + minimum_days * MINUTES_PER_DAY,
            deadline_at=world_minutes + deadline_days * MINUTES_PER_DAY,
            last_progress_at=world_minutes,
            progress=progress,
            target=target,
            version=GOAL_VERSION,
        )
        agent.personal_goal = goal
        agent.goal_selection_count = selection_count
        agent.goal_available_at = world_minutes
        return GoalTransition(EventType.GOAL_STARTED, goal)

    def candidates(
        self,
        agent: AgentState,
        relationships: Sequence[SocialRelationship],
        *,
        world_minutes: float,
        previous_type: PersonalGoalType | None = None,
    ) -> list[GoalCandidate]:
        related = [
            relationship
            for relationship in relationships
            if agent.id in {relationship.agent_a, relationship.agent_b}
        ]
        known_ratio = min(1.0, len(related) / 9.0)
        bond_ratio = min(
            1.0,
            sum(item.state != RelationshipState.NEUTRAL for item in related) / 3.0,
        )
        recent_partner_ratio = min(
            1.0,
            len({memory.other_agent_id for memory in agent.social_memories}) / 9.0,
        )
        financial_pressure = 1.0 - _clamp(
            agent.financial_reserve_days
            / self.parameters.financial_reserve_target_days
        )
        need_pressure = max(agent.hunger / 100.0, (100.0 - agent.energy) / 100.0)
        negative_mood = max(0.0, -agent.mood / 100.0)
        traits = agent.personality
        base_scores = {
            PersonalGoalType.BUILD_SAVINGS: (
                0.24
                + traits.ambition / 100.0 * 0.14
                + traits.responsibility / 100.0 * 0.12
                + financial_pressure * 0.24
                - need_pressure * 0.04
            ),
            PersonalGoalType.SOCIAL_CONNECTION: (
                0.23
                + traits.sociability / 100.0 * 0.22
                + (1.0 - bond_ratio) * 0.10
                + (1.0 - known_ratio) * 0.08
                + traits.generosity / 100.0 * 0.03
            ),
            PersonalGoalType.WORK_STABILITY: (
                0.24
                + traits.responsibility / 100.0 * 0.18
                + traits.ambition / 100.0 * 0.13
                + financial_pressure * 0.12
            ),
            PersonalGoalType.PERSONAL_WELLBEING: (
                0.22
                + traits.responsibility / 100.0 * 0.10
                + need_pressure * 0.24
                + negative_mood * 0.04
            ),
            PersonalGoalType.EXPLORE_SOCIAL_NETWORK: (
                0.20
                + traits.sociability / 100.0 * 0.13
                + traits.impulsivity / 100.0 * 0.10
                + (1.0 - recent_partner_ratio) * 0.20
            ),
        }

        candidates: list[GoalCandidate] = []
        selection_count = agent.goal_selection_count + 1
        for goal_type in PersonalGoalType:
            if agent.goal_cooldowns.get(goal_type, 0.0) > world_minutes:
                continue
            jitter = (
                self._stable_unit(
                    f"{self.seed}:{agent.id}:{selection_count}:{goal_type.value}:selection"
                )
                - 0.5
            ) * 0.18
            repeat_penalty = 0.12 if goal_type == previous_type else 0.0
            candidates.append(
                GoalCandidate(
                    type=goal_type,
                    score=round(
                        _clamp(base_scores[goal_type] + jitter - repeat_penalty),
                        6,
                    ),
                )
            )
        return candidates

    def _update_time_progress(
        self,
        agent: AgentState,
        goal: PersonalGoal,
        *,
        world_minutes: float,
        elapsed_minutes: float,
    ) -> PersonalGoal:
        progress = goal.progress
        last_progress_at = goal.last_progress_at
        if goal.type == PersonalGoalType.BUILD_SAVINGS:
            current = float(agent.money_cents)
            if current > progress:
                last_progress_at = world_minutes
            progress = current
        elif (
            goal.type == PersonalGoalType.PERSONAL_WELLBEING
            and agent.hunger <= self.parameters.healthy_hunger_max
            and agent.energy >= self.parameters.healthy_energy_min
        ):
            progress = min(goal.target, progress + max(0.0, elapsed_minutes))
            if progress > goal.progress:
                last_progress_at = world_minutes

        return goal.model_copy(
            update={
                "progress": max(0.0, min(progress, goal.target)),
                "updated_at": world_minutes,
                "last_progress_at": last_progress_at,
            }
        )

    def _resolve(
        self,
        agent: AgentState,
        world_minutes: float,
    ) -> GoalTransition | None:
        goal = agent.personal_goal
        if goal is None or goal.status != PersonalGoalStatus.ACTIVE:
            return None
        if (
            goal.progress >= goal.target
            and world_minutes >= goal.minimum_duration_until
        ):
            return self._finish(
                agent,
                status=PersonalGoalStatus.COMPLETED,
                reason=PersonalGoalEndReason.TARGET_REACHED,
                event_type=EventType.GOAL_COMPLETED,
                world_minutes=world_minutes,
            )
        if world_minutes >= goal.deadline_at:
            return self._finish(
                agent,
                status=PersonalGoalStatus.ABANDONED,
                reason=PersonalGoalEndReason.DEADLINE_REACHED,
                event_type=EventType.GOAL_ABANDONED,
                world_minutes=world_minutes,
            )
        if (
            world_minutes >= goal.minimum_duration_until
            and world_minutes - goal.last_progress_at
            >= self.parameters.stalled_after_minutes
        ):
            return self._finish(
                agent,
                status=PersonalGoalStatus.ABANDONED,
                reason=PersonalGoalEndReason.STALLED,
                event_type=EventType.GOAL_ABANDONED,
                world_minutes=world_minutes,
            )
        return None

    def _finish(
        self,
        agent: AgentState,
        *,
        status: PersonalGoalStatus,
        reason: PersonalGoalEndReason,
        event_type: EventType,
        world_minutes: float,
    ) -> GoalTransition:
        goal = agent.personal_goal
        if goal is None:
            raise RuntimeError("cannot finish a missing personal goal")
        terminal = goal.model_copy(
            update={
                "status": status,
                "updated_at": world_minutes,
                "ended_at": world_minutes,
                "end_reason": reason,
            }
        )
        agent.personal_goal = terminal
        agent.goal_available_at = (
            world_minutes + self.parameters.replacement_delay_minutes
        )
        agent.goal_cooldowns = {
            **agent.goal_cooldowns,
            terminal.type: world_minutes + self.parameters.repeat_cooldown_minutes,
        }
        return GoalTransition(event_type, terminal)

    def _target_for(
        self,
        agent: AgentState,
        goal_type: PersonalGoalType,
        *,
        selection_count: int,
    ) -> float:
        unit = self._stable_unit(
            f"{self.seed}:{agent.id}:{selection_count}:{goal_type.value}:target"
        )
        if goal_type == PersonalGoalType.BUILD_SAVINGS:
            increment = 4_000 + math.floor(unit * 31) * 100
            return float(math.ceil((agent.money_cents + increment) / 100) * 100)
        if goal_type == PersonalGoalType.SOCIAL_CONNECTION:
            return float(8 + math.floor(unit * 5))
        if goal_type == PersonalGoalType.WORK_STABILITY:
            return float(7 + math.floor(unit * 4))
        if goal_type == PersonalGoalType.PERSONAL_WELLBEING:
            return float(4 + math.floor(unit * 4)) * MINUTES_PER_DAY
        return float(4 + math.floor(unit * 3))

    @staticmethod
    def _duration_days(goal_type: PersonalGoalType) -> tuple[int, int]:
        return {
            PersonalGoalType.BUILD_SAVINGS: (5, 24),
            PersonalGoalType.SOCIAL_CONNECTION: (5, 20),
            PersonalGoalType.WORK_STABILITY: (6, 22),
            PersonalGoalType.PERSONAL_WELLBEING: (4, 18),
            PersonalGoalType.EXPLORE_SOCIAL_NETWORK: (5, 22),
        }[goal_type]

    @staticmethod
    def _stable_unit(value: str) -> float:
        digest = hashlib.sha256(value.encode("utf-8")).digest()
        integer = int.from_bytes(digest[:8], byteorder="big")
        return integer / (2**64 - 1)


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))
