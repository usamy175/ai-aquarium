from pathlib import Path

from fastapi.testclient import TestClient

from ai_aquarium.api import app


def test_health_and_world_endpoints(tmp_path: Path, monkeypatch: object) -> None:
    # pydantic-settings reads the environment when the app lifespan begins.
    import os

    database_url = f"sqlite:///{(tmp_path / 'api.db').as_posix()}"
    os.environ["AQUARIUM_DATABASE_URL"] = database_url
    try:
        with TestClient(app) as client:
            health = client.get("/api/health")
            world = client.get("/api/world")
            with client.websocket_connect("/ws") as websocket:
                websocket_world = websocket.receive_json()["data"]

        assert health.status_code == 200
        assert health.json()["agents"] == 10
        assert world.status_code == 200
        assert len(world.json()["agents"]) == 10
        action_fields = {
            "hunger",
            "energy",
            "money_cents",
            "food_units",
            "profession",
            "workplace_id",
            "work_start_minute",
            "work_end_minute",
            "salary_cents",
            "current_work_day",
            "last_paid_work_day",
            "current_action",
            "action_status",
            "action_duration_minutes",
            "action_progress",
            "action_effect_applied",
        }
        assert action_fields.issubset(world.json()["agents"][0])
        assert action_fields.issubset(websocket_world["agents"][0])
    finally:
        os.environ.pop("AQUARIUM_DATABASE_URL", None)
