from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Protocol


class ClockProvider(Protocol):
    """Port for deterministic UTC time retrieval across auth TTLs and lockouts."""

    def now(self) -> datetime: ...


class SystemClock:
    """Production wall-clock adapter returning timezone-aware UTC datetimes."""

    def now(self) -> datetime:
        return datetime.now(UTC)


class MutableTestClock:
    """Deterministic test clock adapter supporting instant time travel without sleep()."""

    def __init__(self, initial: datetime | None = None) -> None:
        self._current = initial or datetime(2026, 12, 24, 12, 0, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self._current

    def advance(self, seconds: int) -> datetime:
        self._current = self._current + timedelta(seconds=seconds)
        return self._current

    def set(self, moment: datetime) -> None:
        self._current = moment if moment.tzinfo else moment.replace(tzinfo=UTC)
