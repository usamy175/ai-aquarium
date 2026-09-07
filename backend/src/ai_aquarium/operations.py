"""Process-local diagnostics. Never persisted or used as simulation inputs."""

from __future__ import annotations

import time
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class OperationalState(StrEnum):
    OK = "OK"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"


class SimulationHealthReason(StrEnum):
    NOT_RUNNING = "NOT_RUNNING"
    TASK_ENDED = "TASK_ENDED"
    FATAL_EXCEPTION = "FATAL_EXCEPTION"
    AWAITING_FIRST_TICK = "AWAITING_FIRST_TICK"
    STALE_TICK = "STALE_TICK"
    STALE_SAVE = "STALE_SAVE"
    RECENT_EXCEPTION = "RECENT_EXCEPTION"


class OperationError(BaseModel):
    model_config = ConfigDict(frozen=True)

    type: str
    message: str
    timestamp: datetime
    traceback: str


class SimulationHealth(BaseModel):
    model_config = ConfigDict(frozen=True)

    state: OperationalState
    reasons: list[SimulationHealthReason]
    task_alive: bool
    simulation_running: bool
    last_tick_at: datetime | None
    last_save_at: datetime | None
    tick_age_seconds: float | None
    save_age_seconds: float | None
    last_save_duration_seconds: float | None
    last_exception: OperationError | None
    last_persistence_error: OperationError | None


class SimulationMonitor:
    def __init__(
        self,
        *,
        stale_tick_seconds: float,
        stale_save_seconds: float,
        recovered_error_seconds: float,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self.monotonic = monotonic
        self.stale_tick_seconds = stale_tick_seconds
        self.stale_save_seconds = stale_save_seconds
        self.recovered_error_seconds = recovered_error_seconds
        self.running = False
        self.fatal = False
        self.tick_time: float | None = None
        self.save_time: float | None = None
        self.error_time: float | None = None
        self.last_tick_at: datetime | None = None
        self.last_save_at: datetime | None = None
        self.last_save_duration_seconds: float | None = None
        self.last_exception: OperationError | None = None
        self.last_persistence_error: OperationError | None = None

    def tick_succeeded(self) -> None:
        self.tick_time = self.monotonic()
        self.last_tick_at = datetime.now(UTC)

    def save_succeeded(self, duration: float) -> None:
        self.save_time = self.monotonic()
        self.last_save_at = datetime.now(UTC)
        self.last_save_duration_seconds = duration

    def record_error(self, exc: BaseException, *, fatal: bool, persistence: bool = False) -> None:
        self.last_exception = OperationError(
            type=type(exc).__name__,
            message=str(exc)[:2000],
            timestamp=datetime.now(UTC),
            traceback="".join(traceback.format_exception(exc))[-16000:],
        )
        self.error_time = self.monotonic()
        self.fatal = self.fatal or fatal
        if persistence:
            self.last_persistence_error = self.last_exception

    def snapshot(self, *, task_alive: bool) -> SimulationHealth:
        now = self.monotonic()
        tick_age = None if self.tick_time is None else max(0.0, now - self.tick_time)
        save_age = None if self.save_time is None else max(0.0, now - self.save_time)
        reasons: list[SimulationHealthReason] = []
        state = OperationalState.OK
        if self.fatal:
            reasons.append(SimulationHealthReason.FATAL_EXCEPTION)
        if not task_alive:
            reasons.append(SimulationHealthReason.TASK_ENDED)
        if not self.running:
            reasons.append(SimulationHealthReason.NOT_RUNNING)
        if reasons:
            state = OperationalState.FAILED
        else:
            if tick_age is None:
                reasons.append(SimulationHealthReason.AWAITING_FIRST_TICK)
            elif tick_age > self.stale_tick_seconds:
                reasons.append(SimulationHealthReason.STALE_TICK)
            if save_age is None or save_age > self.stale_save_seconds:
                reasons.append(SimulationHealthReason.STALE_SAVE)
            if self.error_time is not None and now - self.error_time < self.recovered_error_seconds:
                reasons.append(SimulationHealthReason.RECENT_EXCEPTION)
            if reasons:
                state = OperationalState.DEGRADED
        return SimulationHealth(
            state=state,
            reasons=reasons,
            task_alive=task_alive,
            simulation_running=self.running and task_alive and not self.fatal,
            last_tick_at=self.last_tick_at,
            last_save_at=self.last_save_at,
            tick_age_seconds=tick_age,
            save_age_seconds=save_age,
            last_save_duration_seconds=self.last_save_duration_seconds,
            last_exception=self.last_exception,
            last_persistence_error=self.last_persistence_error,
        )
