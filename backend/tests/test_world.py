from ai_aquarium.world import create_agents, create_locations


def test_seed_reproduces_initial_agents() -> None:
    locations = create_locations()

    first = create_agents(1234, locations)
    second = create_agents(1234, locations)

    assert [agent.model_dump() for agent in first] == [agent.model_dump() for agent in second]
    assert len(first) == 10
    assert len(locations) == 9


def test_different_seed_changes_initial_agents() -> None:
    locations = create_locations()

    first = create_agents(1, locations)
    second = create_agents(2, locations)

    assert [agent.model_dump() for agent in first] != [agent.model_dump() for agent in second]
