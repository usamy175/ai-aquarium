import time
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
            time.sleep(0.25)
            world = client.get("/api/world")
            with client.websocket_connect("/ws") as websocket:
                websocket_world = websocket.receive_json()["data"]

        assert health.status_code == 200
        assert health.json()["agents"] == 10
        assert world.status_code == 200
        assert world.json()["version"] == "0.10"
        assert websocket_world["version"] == "0.10"
        assert len(world.json()["agents"]) == 10
        action_fields = {
            "hunger",
            "energy",
            "mood",
            "mood_baseline",
            "mood_updated_at",
            "mood_version",
            "money_cents",
            "food_units",
            "profession",
            "workplace_id",
            "work_start_minute",
            "work_end_minute",
            "salary_cents",
            "employment_version",
            "current_work_day",
            "last_paid_work_day",
            "current_action",
            "action_status",
            "action_duration_minutes",
            "action_progress",
            "action_effect_applied",
            "social_partner_id",
            "social_interaction_id",
            "social_cooldown_until",
            "social_memories",
            "personal_goal",
            "goal_selection_count",
            "goal_available_at",
            "goal_cooldowns",
            "personality",
            "last_decision",
        }
        assert action_fields.issubset(world.json()["agents"][0])
        assert action_fields.issubset(websocket_world["agents"][0])
        assert {"category", "functions"}.issubset(websocket_world["locations"][0])
        personality_fields = {
            "sociability",
            "ambition",
            "responsibility",
            "impulsivity",
            "generosity",
        }
        assert personality_fields == set(world.json()["agents"][0]["personality"])
        evaluation = world.json()["agents"][0]["last_decision"]
        assert evaluation is not None
        assert len(evaluation["actions"]) == 7
        candidate = evaluation["actions"][0]
        assert {
            "base_score",
            "score",
            "personality_modifiers",
            "personality_adjustment",
            "personality_scale",
            "mood_adjustment",
            "mood_scale",
            "goal_adjustment",
            "goal_scale",
            "target_agent_id",
        }.issubset(candidate)
        assert {
            "relationships",
            "romantic_interests",
            "romantic_relationships",
            "active_social_interactions",
            "scored_events",
            "story_threads",
        }.issubset(world.json())
        assert {
            "relationships",
            "romantic_interests",
            "romantic_relationships",
            "active_social_interactions",
            "scored_events",
            "story_threads",
        }.issubset(websocket_world)
        assert world.json()["scored_events"]
        scored = world.json()["scored_events"][0]
        assert {
            "event_id",
            "event_type",
            "category",
            "participant_ids",
            "world_timestamp",
            "score",
            "components",
            "story_thread_id",
        }.issubset(scored)
    finally:
        os.environ.pop("AQUARIUM_DATABASE_URL", None)
