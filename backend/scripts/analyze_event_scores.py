from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from ai_aquarium.config import Settings
from ai_aquarium.domain import EventType, ScoredEvent, StoryCategory, WorldEvent, WorldSnapshot
from ai_aquarium.persistence import WorldRepository
from ai_aquarium.simulation import SimulationEngine


def _bucket(score: float) -> str:
    if score < 25:
        return "<25"
    if score < 50:
        return "25-49"
    if score < 75:
        return "50-74"
    return "75+"


async def analyze(
    seed: int,
    days: int,
    director_stream_path: Path | None = None,
) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="ai-aquarium-scoring-") as directory:
        database_path = Path(directory) / "scoring-analysis.db"
        database_url = f"sqlite:///{database_path.as_posix()}"
        settings = Settings(
            database_url=database_url,
            seed=seed,
            save_interval_seconds=100_000,
            recent_event_limit=500,
        )
        repository = WorldRepository(database_url)
        engine = SimulationEngine(settings, repository)
        scored_by_id: dict[str, ScoredEvent] = {}
        source_by_id: dict[str, WorldEvent] = {}
        thread_by_event_id: dict[str, dict[str, object] | None] = {}
        thread_ids: set[str] = set()
        max_hunger = 0.0
        min_energy = 100.0
        min_money_cents = min(agent.money_cents for agent in engine.agents)

        def consume(snapshot: WorldSnapshot) -> None:
            nonlocal max_hunger, min_energy, min_money_cents
            sources = {event.id: event for event in snapshot.events}
            threads = {thread.id: thread for thread in snapshot.story_threads}
            for scored in reversed(snapshot.scored_events):
                scored_by_id.setdefault(scored.event_id, scored)
                source = sources.get(scored.event_id)
                if source is not None:
                    source_by_id.setdefault(scored.event_id, source)
                if scored.event_id not in thread_by_event_id:
                    thread = (
                        threads.get(scored.story_thread_id)
                        if scored.story_thread_id is not None
                        else None
                    )
                    thread_by_event_id[scored.event_id] = (
                        thread.model_dump(mode="json") if thread is not None else None
                    )
                if scored.story_thread_id is not None:
                    thread_ids.add(scored.story_thread_id)
            max_hunger = max(max_hunger, *(agent.hunger for agent in snapshot.agents))
            min_energy = min(min_energy, *(agent.energy for agent in snapshot.agents))
            min_money_cents = min(
                min_money_cents, *(agent.money_cents for agent in snapshot.agents)
            )

        consume(engine.snapshot())
        steps = days * 24 * 12
        for _ in range(steps):
            consume(await engine.step(1.0))
        final = engine.snapshot()
        repository.close()

    scored_events = sorted(scored_by_id.values(), key=lambda item: item.event_sequence)
    if director_stream_path is not None:
        director_stream_path.write_text(
            json.dumps(
                [
                    {
                        "scoredEvent": item.model_dump(mode="json"),
                        "sourceEvent": (
                            source_by_id[item.event_id].model_dump(mode="json")
                            if item.event_id in source_by_id
                            else None
                        ),
                        "storyThread": thread_by_event_id.get(item.event_id),
                    }
                    for item in scored_events
                ],
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    scores = [item.score for item in scored_events]
    buckets: Counter[str] = Counter(_bucket(score) for score in scores)
    event_types = Counter(item.event_type for item in scored_events)
    types_by_bucket: dict[str, Counter[EventType]] = defaultdict(Counter)
    for item in scored_events:
        types_by_bucket[_bucket(item.score)][item.event_type] += 1
    largest_thread = max(final.story_threads, key=lambda item: item.event_count, default=None)
    high_events = [item for item in scored_events if item.score >= 75]
    return {
        "seed": seed,
        "simulated_days": days,
        "total_events": len(scored_events),
        "score_min": min(scores, default=0),
        "score_mean": round(statistics.fmean(scores), 2) if scores else 0,
        "score_max": max(scores, default=0),
        "buckets": {name: buckets[name] for name in ("<25", "25-49", "50-74", "75+")},
        "predominant_types": {
            name: [(event_type.value, count) for event_type, count in counter.most_common(5)]
            for name, counter in sorted(types_by_bucket.items())
        },
        "repetition_penalized": sum(
            item.components.repetition < 0 for item in scored_events
        ),
        "continuity_benefited": sum(
            item.components.continuity > 0 for item in scored_events
        ),
        "story_threads_created": len(thread_ids),
        "active_threads": sum(thread.active for thread in final.story_threads),
        "expired_threads": engine.event_scoring_system.state().expired_thread_count,
        "largest_thread": (
            {
                "id": largest_thread.id,
                "events": largest_thread.event_count,
                "cumulative_score": largest_thread.cumulative_score,
            }
            if largest_thread is not None
            else None
        ),
        "high_score_romance_share": round(
            sum(item.category == StoryCategory.ROMANCE for item in high_events)
            / len(high_events),
            4,
        )
        if high_events
        else 0,
        "max_routine_score": max(
            (
                item.score
                for item in scored_events
                if item.category == StoryCategory.ROUTINE
            ),
            default=0,
        ),
        "economy_events_50_plus": sum(
            item.category == StoryCategory.ECONOMY and item.score >= 50
            for item in scored_events
        ),
        "behavioral_baseline": {
            "conversations": event_types[EventType.CONVERSATION_FINISHED],
            "shifts": event_types[EventType.SALARY_RECEIVED],
            "purchases": event_types[EventType.FOOD_PURCHASED],
            "home_changes": event_types[EventType.HOME_CHANGED],
            "romantic_relationship_starts": event_types[
                EventType.ROMANTIC_RELATIONSHIP_STARTED
            ],
            "max_hunger": round(max_hunger, 2),
            "min_energy": round(min_energy, 2),
            "min_money_cents": min_money_cents,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze deterministic event scores.")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--days", type=int, default=10)
    parser.add_argument(
        "--director-stream",
        type=Path,
        default=None,
        help="Optional JSON output for the frontend Director replay.",
    )
    arguments = parser.parse_args()
    print(
        json.dumps(
            asyncio.run(analyze(arguments.seed, arguments.days, arguments.director_stream)),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
