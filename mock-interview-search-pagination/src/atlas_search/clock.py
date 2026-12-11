"""Time dependencies for expiry without wall-clock coupling."""

from typing import Protocol
import time


class Clock(Protocol):
    def now(self) -> float: ...


class SystemClock:
    def now(self) -> float:
        return time.monotonic()


class ManualClock:
    """Clock used by simulations and deterministic integration tests."""

    def __init__(self, initial: float = 0.0) -> None:
        self._current = initial

    def now(self) -> float:
        return self._current

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("time cannot move backwards")
        self._current += seconds
