import pytest
from pydantic import ValidationError

from ai_aquarium.domain import AgentState, EventType
from ai_aquarium.needs import advance_agent_needs


def make_agent(*, hunger: float = 20, energy: float = 80) -> AgentState:
    return AgentState(
        id="agent-test",
        name="Teste",
        age=30,
        x=0,
        y=0,
        target_x=10,
        target_y=10,
        speed=20,
        color="#ffffff",
        activity="Caminhando",
        home_id="home-1",
        hunger=hunger,
        energy=energy,
    )


def test_needs_advance_by_simulated_minutes() -> None:
    agent = make_agent()

    advance_agent_needs(
        agent,
        60,
        hunger_increase_per_minute=0.04,
        energy_decrease_per_minute=0.025,
    )

    assert agent.hunger == pytest.approx(22.4)
    assert agent.energy == pytest.approx(78.5)


def test_needs_are_clamped_to_valid_bounds() -> None:
    agent = make_agent(hunger=99, energy=1)

    advance_agent_needs(
        agent,
        1_000,
        hunger_increase_per_minute=1,
        energy_decrease_per_minute=1,
    )

    assert agent.hunger == 100
    assert agent.energy == 0


def test_need_thresholds_emit_once_when_crossed() -> None:
    agent = make_agent(hunger=74.9, energy=25.1)

    alerts = advance_agent_needs(
        agent,
        5,
        hunger_increase_per_minute=0.04,
        energy_decrease_per_minute=0.025,
    )
    repeated_alerts = advance_agent_needs(
        agent,
        5,
        hunger_increase_per_minute=0.04,
        energy_decrease_per_minute=0.025,
    )

    assert [alert.event_type for alert in alerts] == [
        EventType.HUNGER_HIGH,
        EventType.ENERGY_LOW,
    ]
    assert repeated_alerts == []


def test_agent_model_rejects_need_values_outside_bounds() -> None:
    with pytest.raises(ValidationError):
        make_agent(hunger=101)
    with pytest.raises(ValidationError):
        make_agent(energy=-1)
