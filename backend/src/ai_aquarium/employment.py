import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from math import floor

from ai_aquarium.clock import MINUTES_PER_DAY
from ai_aquarium.domain import ActionType, AgentState, WorldTime

EMPLOYMENT_VERSION = 2


@dataclass(frozen=True)
class JobDefinition:
    id: str
    profession: str
    workplace_id: str
    work_start_minute: int
    work_end_minute: int
    salary_cents: int


JOB_DEFINITIONS: tuple[JobDefinition, ...] = (
    JobDefinition("artisan", "Artesão", "workplace", 9 * 60, 17 * 60, 1_300),
    JobDefinition("market-clerk", "Atendente de mercado", "market", 8 * 60, 16 * 60, 1_300),
    JobDefinition("barista", "Barista", "cafe-aurora", 8 * 60 + 30, 16 * 60 + 30, 1_200),
    JobDefinition(
        "office-assistant",
        "Assistente administrativo",
        "office-blue",
        10 * 60,
        18 * 60,
        1_500,
    ),
    JobDefinition("mechanic", "Mecânico", "workshop-ruby", 11 * 60, 19 * 60, 1_600),
)

JOB_SLOT_IDS: tuple[str, ...] = (
    "market-clerk",
    "artisan",
    "barista",
    "office-assistant",
    "market-clerk",
    "artisan",
    "barista",
    "office-assistant",
    "market-clerk",
    "mechanic",
)
JOBS_BY_ID = {job.id: job for job in JOB_DEFINITIONS}


def _employment_order(seed: int, agent_id: str) -> bytes:
    return hashlib.sha256(f"{seed}:{agent_id}:employment-v2".encode()).digest()


def generate_employment(
    seed: int, agent_ids: Sequence[str]
) -> dict[str, JobDefinition]:
    """Assign centralized job slots without reading personality or mutable state."""

    ordered_ids = sorted(set(agent_ids), key=lambda agent_id: _employment_order(seed, agent_id))
    return {
        agent_id: JOBS_BY_ID[JOB_SLOT_IDS[index % len(JOB_SLOT_IDS)]]
        for index, agent_id in enumerate(ordered_ids)
    }


def apply_employment(agent: AgentState, job: JobDefinition) -> None:
    agent.profession = job.profession
    agent.workplace_id = job.workplace_id
    agent.work_start_minute = job.work_start_minute
    agent.work_end_minute = job.work_end_minute
    agent.salary_cents = job.salary_cents
    agent.employment_version = EMPLOYMENT_VERSION


def migrate_employment(
    agent: AgentState, assignments: dict[str, JobDefinition]
) -> bool:
    """Upgrade a legacy job once doing so cannot alter a committed work shift."""

    if agent.employment_version >= EMPLOYMENT_VERSION:
        return False
    if agent.current_action == ActionType.WORK:
        return False
    apply_employment(agent, assignments[agent.id])
    return True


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
        agent.total_income_cents += agent.salary_cents
        agent.last_paid_work_day = work_day
        return SalaryPayment(
            applied=True,
            work_day=work_day,
            money_before_cents=before,
            money_after_cents=agent.money_cents,
            salary_cents=agent.salary_cents,
        )
