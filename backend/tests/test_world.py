from collections import Counter

from ai_aquarium.domain import LocationCategory, LocationFunction
from ai_aquarium.employment import EMPLOYMENT_VERSION, generate_employment
from ai_aquarium.world import (
    MAP_HEIGHT,
    MAP_WIDTH,
    choose_destination,
    create_agents,
    create_locations,
)


def test_seed_reproduces_initial_agents() -> None:
    locations = create_locations()

    first = create_agents(1234, locations)
    second = create_agents(1234, locations)

    assert [agent.model_dump() for agent in first] == [agent.model_dump() for agent in second]
    assert len(first) == 10
    assert len(locations) == 12


def test_different_seed_changes_initial_agents() -> None:
    locations = create_locations()

    first = create_agents(1, locations)
    second = create_agents(2, locations)

    assert [agent.model_dump() for agent in first] != [agent.model_dump() for agent in second]


def test_world_v2_locations_are_structured_and_inside_map_bounds() -> None:
    locations = create_locations()
    by_id = {location.id: location for location in locations}

    assert {"cafe-aurora", "office-blue", "workshop-ruby"}.issubset(by_id)
    assert by_id["market"].category == LocationCategory.COMMERCE
    assert set(by_id["market"].functions) == {
        LocationFunction.WORKPLACE,
        LocationFunction.FOOD_RETAIL,
    }
    assert by_id["cafe-aurora"].category == LocationCategory.COMMERCE
    assert by_id["office-blue"].category == LocationCategory.OFFICE
    assert by_id["workshop-ruby"].category == LocationCategory.WORKSHOP
    assert all(
        0 <= location.x < location.x + location.width <= MAP_WIDTH
        and 0 <= location.y < location.y + location.height <= MAP_HEIGHT
        for location in locations
    )


def test_seeded_jobs_are_diverse_deterministic_and_use_every_workplace() -> None:
    locations = create_locations()
    agents = create_agents(2026, locations)
    repeated = create_agents(2026, locations)
    assignments = generate_employment(2026, [agent.id for agent in agents])
    reversed_assignments = generate_employment(
        2026, [agent.id for agent in reversed(agents)]
    )
    work_locations = {
        location.id
        for location in locations
        if LocationFunction.WORKPLACE in location.functions
    }

    assert assignments == reversed_assignments
    assert [
        (
            agent.profession,
            agent.workplace_id,
            agent.work_start_minute,
            agent.work_end_minute,
            agent.salary_cents,
        )
        for agent in agents
    ] == [
        (
            agent.profession,
            agent.workplace_id,
            agent.work_start_minute,
            agent.work_end_minute,
            agent.salary_cents,
        )
        for agent in repeated
    ]
    assert {agent.workplace_id for agent in agents} == work_locations
    assert len({agent.profession for agent in agents}) == 5
    assert {agent.work_start_minute for agent in agents} == {
        8 * 60,
        8 * 60 + 30,
        9 * 60,
        10 * 60,
        11 * 60,
    }
    assert min(agent.salary_cents for agent in agents) == 1_200
    assert max(agent.salary_cents for agent in agents) == 1_600
    assert all(agent.employment_version == EMPLOYMENT_VERSION for agent in agents)
    assert Counter(agent.workplace_id for agent in agents) == Counter(
        {
            "market": 3,
            "workplace": 2,
            "cafe-aurora": 2,
            "office-blue": 2,
            "workshop-ruby": 1,
        }
    )


def test_every_new_location_is_a_reachable_seeded_destination() -> None:
    locations = create_locations()
    agent = create_agents(2026, locations)[0]
    reached: set[str] = set()

    for journey_index in range(500):
        agent.journey_index = journey_index
        location, x, y = choose_destination(locations, 2026, agent)
        assert location.x <= x <= location.x + location.width
        assert location.y <= y <= location.y + location.height
        reached.add(location.id)

    assert {"cafe-aurora", "office-blue", "workshop-ruby"}.issubset(reached)
