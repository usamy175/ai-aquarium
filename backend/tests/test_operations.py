import asyncio
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai_aquarium.api import app
from ai_aquarium.config import Settings
from ai_aquarium.operations import OperationalState, SimulationHealthReason, SimulationMonitor
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


def monitor() -> tuple[SimulationMonitor, list[float]]:
    now = [100.0]
    result = SimulationMonitor(
        stale_tick_seconds=10, stale_save_seconds=30, recovered_error_seconds=60,
        monotonic=lambda: now[0],
    )
    result.running = True
    result.tick_succeeded()
    result.save_succeeded(0.1)
    return result, now


def test_health_uses_monotonic_tick_and_save_ages() -> None:
    state, now = monitor()
    assert state.snapshot(task_alive=True).state == OperationalState.OK
    now[0] += 11
    view = state.snapshot(task_alive=True)
    assert view.state == OperationalState.DEGRADED
    assert view.tick_age_seconds == 11
    assert view.reasons == [SimulationHealthReason.STALE_TICK]
    now[0] += 20
    state.tick_succeeded()
    view = state.snapshot(task_alive=True)
    assert view.reasons == [SimulationHealthReason.STALE_SAVE]
    assert view.last_save_duration_seconds == 0.1


def test_error_evidence_survives_recovery_window_and_task_end_is_failed() -> None:
    state, now = monitor()
    try:
        raise RuntimeError("controlled error")
    except RuntimeError as exc:
        state.record_error(exc, fatal=False)
    error = state.last_exception
    assert error is not None and "RuntimeError" in error.traceback
    assert state.snapshot(task_alive=True).state == OperationalState.DEGRADED
    now[0] += 61
    state.tick_succeeded()
    state.save_succeeded(0.2)
    assert state.snapshot(task_alive=True).state == OperationalState.OK
    assert state.last_exception == error
    assert state.snapshot(task_alive=False).state == OperationalState.FAILED


def make_engine(tmp_path: Path) -> SimulationEngine:
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'world.db').as_posix()}",
        tick_seconds=0.01, save_interval_seconds=0.03,
    )
    return SimulationEngine(settings, WorldRepository(settings.database_url))


async def wait_for(predicate: Callable[[], bool]) -> None:
    # Tests below use explicit bounded waits rather than a long simulated world.
    async with asyncio.timeout(3):
        while not predicate():
            await asyncio.sleep(0.01)


@pytest.mark.asyncio
async def test_live_start_shutdown_and_new_engine_restart_are_healthy(tmp_path: Path) -> None:
    for _ in range(2):
        engine = make_engine(tmp_path)
        await engine.start()
        await wait_for(lambda engine=engine: engine.health().state == OperationalState.OK)
        assert engine.health().last_save_at is not None
        assert engine.health().last_tick_at is not None
        await engine.stop()
        assert not engine.health().task_alive


@pytest.mark.asyncio
async def test_fatal_loop_does_not_save_partial_mutations_and_restart_recovers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    engine = make_engine(tmp_path)
    durable_balance = engine.agents[0].money_cents

    async def broken_step(seconds: float) -> None:
        engine.agents[0].money_cents = 1
        raise RuntimeError("injected domain failure")

    monkeypatch.setattr(engine, "step", broken_step)
    await engine.start()
    await wait_for(lambda: engine.monitor.fatal)
    view = engine.health()
    assert view.state == OperationalState.FAILED
    assert not view.task_alive
    assert view.last_exception is not None
    assert view.last_exception.timestamp and "injected domain failure" in caplog.text
    await engine.stop()
    restored = make_engine(tmp_path)
    assert restored.agents[0].money_cents == durable_balance
    await restored.start()
    await wait_for(lambda: restored.health().state == OperationalState.OK)
    assert restored.health().last_exception is None
    await restored.stop()


@pytest.mark.asyncio
async def test_save_error_is_fatal_recorded_and_preserves_last_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = make_engine(tmp_path)
    await engine._save()
    last_save = engine.health().last_save_at

    def fail_save(**kwargs: object) -> None:
        raise OSError("injected disk failure")

    monkeypatch.setattr(engine.repository, "save", fail_save)
    with pytest.raises(OSError, match="injected disk failure"):
        await engine._save()
    assert engine.health().state == OperationalState.FAILED
    assert engine.health().last_persistence_error is not None
    assert engine.health().last_save_at == last_save
    await engine.stop()


@pytest.mark.asyncio
async def test_shutdown_waits_for_inflight_save_before_closing_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import threading

    engine = make_engine(tmp_path)
    original = engine.repository.save
    entered, release = threading.Event(), threading.Event()

    def slow_save(**kwargs: object) -> None:
        entered.set()
        assert release.wait(3)
        original(**kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(engine.repository, "save", slow_save)
    save = asyncio.create_task(engine._save())
    await wait_for(entered.is_set)
    save.cancel()
    await asyncio.sleep(0.02)
    assert not save.done()
    release.set()
    with pytest.raises(asyncio.CancelledError):
        await save
    assert engine.health().last_save_at is not None
    engine.repository.close()


def test_http_health_and_readiness_reveal_failed_task(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AQUARIUM_DATABASE_URL", f"sqlite:///{tmp_path.as_posix()}/api.db")
    monkeypatch.setenv("AQUARIUM_CAPTURE_DIRECTORY", str(tmp_path / "raw"))
    monkeypatch.setenv("AQUARIUM_SHORTS_DIRECTORY", str(tmp_path / "shorts"))
    monkeypatch.setenv("AQUARIUM_TICK_SECONDS", "0.01")
    with TestClient(app) as client:
        deadline = time.monotonic() + 3
        while client.get("/api/readiness").status_code != 200:
            assert time.monotonic() < deadline
            time.sleep(0.01)
        engine = app.state.engine

        async def failure(seconds: float) -> None:
            raise RuntimeError("HTTP failure injection")

        monkeypatch.setattr(engine, "step", failure)
        while not engine.monitor.fatal:
            assert time.monotonic() < deadline
            time.sleep(0.01)
        health = client.get("/api/health")
        assert health.status_code == 200  # process liveness
        assert health.json()["process_status"] == "OK"
        assert health.json()["status"] == "FAILED"
        ready = client.get("/api/readiness")
        assert ready.status_code == 503
        assert ready.json()["simulation"]["last_exception"]["message"] == "HTTP failure injection"
        assert ready.json()["simulation"]["task_alive"] is False
        # World transport remains the unchanged v0.10; it cannot gate diagnostics.
        with client.websocket_connect("/ws") as websocket:
            assert websocket.receive_json()["data"]["version"] == "0.10"
