from dataclasses import dataclass
from math import floor

from ai_aquarium.clock import MINUTES_PER_DAY
from ai_aquarium.domain import AgentState, WorldTime


@dataclass(frozen=True)
class WorkPolicy:
    commute_lead_minutes: int
    latest_start_grace_minutes: int


@dataclass(frozen=True)
class SalaryPayment:
    applied: bool
    work_day: int | None
    money_before_cents: int
    money_after_cents: int
    salary_cents: int


class EmploymentService:
    """Owns daily work eligibility, schedule math, and idempotent salary payment."""

    def __init__(self, policy: WorkPolicy) -> None:
        self.policy = policy

    def available_work_day(
        self, agent: AgentState, world_time: WorldTime
    ) -> int | None:
        if agent.current_work_day is not None:
            return None
        day = world_time.day
        if agent.last_paid_work_day >= day:
            return None
        minute_of_day = world_time.total_minutes - (day - 1) * MINUTES_PER_DAY
        departure_minute = agent.work_start_minute - self.policy.commute_lead_minutes
        latest_minute = (
            agent.work_start_minute + self.policy.latest_start_grace_minutes
        )
        if (
            departure_minute <= minute_of_day <= latest_minute
            and minute_of_day < agent.work_end_minute
        ):
            return day
        return None

    def work_urgency(self, agent: AgentState, world_time: WorldTime) -> float:
        """Return a continuous urgency inside the already-valid work window."""
        if self.available_work_day(agent, world_time) is None:
            return 0.0
        minute_of_day = (
            world_time.total_minutes - (world_time.day - 1) * MINUTES_PER_DAY
        )
        departure = agent.work_start_minute - self.policy.commute_lead_minutes
        ramp_minutes = max(1, agent.work_start_minute - departure)
        normalized = max(0.0, min(1.0, (minute_of_day - departure) / ramp_minutes))
        eased = normalized * normalized * (3 - 2 * normalized)
        return 0.65 + 0.35 * eased

    @staticmethod
    def shift_start_total(agent: AgentState, work_day: int) -> float:
        return (work_day - 1) * MINUTES_PER_DAY + agent.work_start_minute

    @staticmethod
    def shift_end_total(agent: AgentState, work_day: int) -> float:
        return (work_day - 1) * MINUTES_PER_DAY + agent.work_end_minute

    def remaining_shift_minutes(
        self, agent: AgentState, work_day: int, world_minutes: float
    ) -> float:
        start = self.shift_start_total(agent, work_day)
        end = self.shift_end_total(agent, work_day)
        return max(0.0, end - max(world_minutes, start))

    def start_work_day(self, agent: AgentState, world_minutes: float) -> int:
        day = floor(world_minutes / MINUTES_PER_DAY) + 1
        agent.current_work_day = day
        return day

    @staticmethod
    def pay_salary(agent: AgentState) -> SalaryPayment:
        work_day = agent.current_work_day
        before = agent.money_cents
        if work_day is None or agent.last_paid_work_day >= work_day:
            return SalaryPayment(
                applied=False,
                work_day=work_day,
                money_before_cents=before,
                money_after_cents=before,
                salary_cents=agent.salary_cents,
            )
        agent.money_cents += agent.salary_cents
        agent.last_paid_work_day = work_day
        return SalaryPayment(
            applied=True,
            work_day=work_day,
            money_before_cents=before,
            money_after_cents=agent.money_cents,
            salary_cents=agent.salary_cents,
        )
