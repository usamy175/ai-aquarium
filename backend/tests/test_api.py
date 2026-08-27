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

        assert health.status_code == 200
        assert health.json()["agents"] == 10
        assert world.status_code == 200
        assert len(world.json()["agents"]) == 10
    finally:
        os.environ.pop("AQUARIUM_DATABASE_URL", None)
