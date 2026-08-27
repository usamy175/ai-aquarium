from dataclasses import dataclass

from ai_aquarium.domain import AgentState, EventType

MIN_NEED_VALUE = 0.0
MAX_NEED_VALUE = 100.0
HUNGER_HIGH_THRESHOLD = 75.0
ENERGY_LOW_THRESHOLD = 25.0


@dataclass(frozen=True)
class NeedAlert:
    """Describes a threshold crossing that should become a domain event."""

    event_type: EventType
    need: str
    previous_value: float
    current_value: float
    threshold: float


def advance_agent_needs(
    agent: AgentState,
    simulated_minutes: float,
    *,
    hunger_increase_per_minute: float,
    energy_decrease_per_minute: float,
) -> list[NeedAlert]:
    """Advance hunger (bad when high) and energy (good when high)."""

    if simulated_minutes < 0:
        raise ValueError("simulated_minutes must be non-negative")
    if hunger_increase_per_minute < 0 or energy_decrease_per_minute < 0:
        raise ValueError("need rates must be non-negative")

    previous_hunger = agent.hunger
    previous_energy = agent.energy
    agent.hunger = _clamp(
        previous_hunger + simulated_minutes * hunger_increase_per_minute
    )
    agent.energy = _clamp(
        previous_energy - simulated_minutes * energy_decrease_per_minute
    )

    alerts: list[NeedAlert] = []
    if previous_hunger < HUNGER_HIGH_THRESHOLD <= agent.hunger:
        alerts.append(
            NeedAlert(
                event_type=EventType.HUNGER_HIGH,
                need="hunger",
                previous_value=previous_hunger,
                current_value=agent.hunger,
                threshold=HUNGER_HIGH_THRESHOLD,
            )
        )
    if previous_energy > ENERGY_LOW_THRESHOLD >= agent.energy:
        alerts.append(
            NeedAlert(
                event_type=EventType.ENERGY_LOW,
                need="energy",
                previous_value=previous_energy,
                current_value=agent.energy,
                threshold=ENERGY_LOW_THRESHOLD,
            )
        )
    return alerts


def _clamp(value: float) -> float:
    return max(MIN_NEED_VALUE, min(MAX_NEED_VALUE, value))


def recover_hunger(agent: AgentState, amount: float) -> None:
    """Reduce hunger without allowing it to leave the domain bounds."""

    if amount < 0:
        raise ValueError("hunger recovery must be non-negative")
    agent.hunger = _clamp(agent.hunger - amount)


def recover_energy(agent: AgentState, amount: float) -> None:
    """Increase energy without allowing it to leave the domain bounds."""

    if amount < 0:
        raise ValueError("energy recovery must be non-negative")
    agent.energy = _clamp(agent.energy + amount)
