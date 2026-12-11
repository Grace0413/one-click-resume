"""Injectable monotonic clocks."""

from typing import Protocol
import time


class Clock(Protocol):
    def now(self) -> float: ...


class SystemClock:
    def now(self) -> float:
        return time.monotonic()


class ManualClock:
    def __init__(self, initial: float = 0):
        self._current = initial

    def now(self) -> float:
        return self._current

    def advance(self, seconds: float):
        if seconds < 0:
            raise ValueError("time cannot move backwards")
        self._current += seconds
