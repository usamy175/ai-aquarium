import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ai_aquarium.capture import (
    CaptureTooLargeError,
    CaptureValidationError,
    RawCaptureStorage,
    StoredCaptureReference,
    decode_capture_metadata,
)
from ai_aquarium.capture_recovery import CaptureBusyError
from ai_aquarium.config import Settings
from ai_aquarium.domain import WebSocketEnvelope, WorldEvent, WorldSnapshot
from ai_aquarium.operations import OperationalState
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine
from ai_aquarium.storage_status import StorageMonitor, StorageState, StorageStatus


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings()
    repository = WorldRepository(
        settings.database_url,
        initial_money_cents=settings.initial_agent_money_cents,
        initial_food_units=settings.initial_agent_food_units,
        work_start_minute=settings.work_start_minute,
        work_end_minute=settings.work_end_minute,
        work_salary_cents=settings.work_salary_cents,
    )
    engine = SimulationEngine(settings, repository)
    app.state.settings = settings
    app.state.engine = engine
    app.state.storage_monitor = StorageMonitor(settings)
    app.state.storage_lock = asyncio.Lock()
    await engine.start()
    try:
        yield
    finally:
        await engine.stop()


app = FastAPI(title="AI Aquarium API", version="0.1.0", lifespan=lifespan)
settings_for_middleware = Settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings_for_middleware.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def get_engine(request: Request) -> SimulationEngine:
    return request.app.state.engine  # type: ignore[no-any-return]


@app.get("/api/health")
async def health(request: Request) -> JSONResponse:
    engine = get_engine(request)
    simulation = engine.health()
    return JSONResponse({
        "status": simulation.state.value,
        "process_status": OperationalState.OK.value,
        "version": "0.1.0", "agents": len(engine.agents),
        "simulation": simulation.model_dump(mode="json"),
    })


async def storage_status(request: Request) -> StorageStatus:
    monitor: StorageMonitor = request.app.state.storage_monitor
    async with request.app.state.storage_lock:
        return await asyncio.to_thread(monitor.status)


@app.get("/api/storage", response_model=StorageStatus)
async def storage(request: Request) -> StorageStatus:
    return await storage_status(request)


@app.get("/api/readiness")
async def readiness(request: Request) -> JSONResponse:
    disk = await storage_status(request)
    simulation = get_engine(request).health()
    state = simulation.state
    if disk.state == StorageState.CRITICAL:
        state = OperationalState.FAILED
    elif disk.state == StorageState.WARNING and state == OperationalState.OK:
        state = OperationalState.DEGRADED
    return JSONResponse({
        "state": state.value,
        "process_status": OperationalState.OK.value,
        "simulation": simulation.model_dump(mode="json"),
        "storage": disk.model_dump(mode="json"),
    }, status_code=200 if state == OperationalState.OK else 503)


@app.get("/api/world", response_model=WorldSnapshot)
async def world(request: Request) -> WorldSnapshot:
    return get_engine(request).snapshot()


@app.get("/api/events", response_model=list[WorldEvent])
async def events(
    request: Request, limit: int = Query(default=30, ge=1, le=100)
) -> list[WorldEvent]:
    return get_engine(request).snapshot().events[:limit]


@app.post("/api/captures/raw", response_model=StoredCaptureReference, status_code=201)
async def upload_raw_capture(
    request: Request,
    x_aquarium_capture_metadata: str = Header(),
) -> StoredCaptureReference:
    """Accept one validated WebM plus its bounded metadata; never a client path."""

    settings: Settings = request.app.state.settings
    try:
        metadata = decode_capture_metadata(
            x_aquarium_capture_metadata,
            maximum_bytes=settings.capture_metadata_header_max_bytes,
        )
        storage = RawCaptureStorage(
            settings.capture_directory,
            maximum_bytes=settings.capture_max_upload_bytes,
        )
        return await storage.store(
            request.stream(),
            content_type=request.headers.get("content-type", ""),
            metadata=metadata,
        )
    except CaptureTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except CaptureBusyError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except CaptureValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.websocket("/ws")
async def websocket_updates(websocket: WebSocket) -> None:
    await websocket.accept()
    engine: SimulationEngine = websocket.app.state.engine
    queue = engine.subscribe()
    try:
        initial = WebSocketEnvelope(type="world_update", data=engine.snapshot())
        await websocket.send_json(initial.model_dump(mode="json"))
        while True:
            envelope = await queue.get()
            await websocket.send_json(envelope.model_dump(mode="json"))
    except WebSocketDisconnect:
        pass
    finally:
        engine.unsubscribe(queue)
