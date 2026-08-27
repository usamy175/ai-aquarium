from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from ai_aquarium.config import Settings
from ai_aquarium.domain import WebSocketEnvelope, WorldEvent, WorldSnapshot
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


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
    allow_methods=["GET"],
    allow_headers=["*"],
)


def get_engine(request: Request) -> SimulationEngine:
    return request.app.state.engine  # type: ignore[no-any-return]


@app.get("/api/health")
async def health(request: Request) -> dict[str, str | int]:
    engine = get_engine(request)
    return {"status": "ok", "version": "0.1.0", "agents": len(engine.agents)}


@app.get("/api/world", response_model=WorldSnapshot)
async def world(request: Request) -> WorldSnapshot:
    return get_engine(request).snapshot()


@app.get("/api/events", response_model=list[WorldEvent])
async def events(
    request: Request, limit: int = Query(default=30, ge=1, le=100)
) -> list[WorldEvent]:
    return get_engine(request).snapshot().events[:limit]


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
