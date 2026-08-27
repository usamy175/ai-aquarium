import pytest

from ai_aquarium.clock import WorldClock


def test_clock_advances_at_configured_rate() -> None:
    clock = WorldClock(total_minutes=6 * 60)

    value = clock.advance(real_seconds=12, minutes_per_real_second=5)

    assert (value.day, value.hour, value.minute) == (1, 7, 0)


def test_clock_rolls_over_to_next_day() -> None:
    clock = WorldClock(total_minutes=23 * 60 + 55)

    value = clock.advance(real_seconds=2, minutes_per_real_second=5)

    assert (value.day, value.hour, value.minute) == (2, 0, 5)


@pytest.mark.parametrize("seconds,rate", [(-1, 5), (1, 0), (1, -2)])
def test_clock_rejects_invalid_advancement(seconds: float, rate: float) -> None:
    clock = WorldClock()
    with pytest.raises(ValueError):
        clock.advance(seconds, rate)
