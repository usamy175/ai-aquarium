import math

from ai_aquarium.domain import WorldTime

MINUTES_PER_DAY = 24 * 60


class WorldClock:
    """Converts real elapsed seconds into accelerated simulation time."""

    def __init__(self, total_minutes: float = 6 * 60) -> None:
        if total_minutes < 0:
            raise ValueError("total_minutes must be non-negative")
        self._total_minutes = total_minutes

    @property
    def total_minutes(self) -> float:
        return self._total_minutes

    def advance(self, real_seconds: float, minutes_per_real_second: float) -> WorldTime:
        if real_seconds < 0:
            raise ValueError("real_seconds must be non-negative")
        if minutes_per_real_second <= 0:
            raise ValueError("minutes_per_real_second must be positive")
        self._total_minutes += real_seconds * minutes_per_real_second
        return self.snapshot()

    def snapshot(self) -> WorldTime:
        whole_minutes = math.floor(self._total_minutes)
        day = whole_minutes // MINUTES_PER_DAY + 1
        minute_of_day = whole_minutes % MINUTES_PER_DAY
        return WorldTime(
            day=day,
            hour=minute_of_day // 60,
            minute=minute_of_day % 60,
            total_minutes=self._total_minutes,
        )
