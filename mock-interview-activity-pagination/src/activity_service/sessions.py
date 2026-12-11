"""Bounded immutable history sessions."""

from collections import OrderedDict
from dataclasses import dataclass
from threading import RLock
from typing import Protocol
from uuid import uuid4
import time

from .errors import SessionExpired
from .models import Activity


class Clock(Protocol):
    def now(self) -> float: ...


class SystemClock:
    def now(self) -> float:
        return time.monotonic()


class ManualClock:
    def __init__(self, initial: float = 0):
        self._value = initial

    def now(self) -> float:
        return self._value

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("time cannot move backwards")
        self._value += seconds


@dataclass(frozen=True)
class HistorySession:
    id: str
    fingerprint: str
    entries: tuple[Activity, ...]
    expires_at: float


class SessionStore:
    def __init__(self, clock: Clock, ttl: float, capacity: int):
        if ttl <= 0 or capacity < 1:
            raise ValueError("session TTL and capacity must be positive")
        self._clock = clock
        self._ttl = ttl
        self._capacity = capacity
        self._lock = RLock()
        self._sessions: OrderedDict[str, HistorySession] = OrderedDict()

    def create(self, fingerprint: str, entries: tuple[Activity, ...]) -> HistorySession:
        with self._lock:
            self._purge()
            session = HistorySession(uuid4().hex, fingerprint, tuple(entries),
                                     self._clock.now() + self._ttl)
            self._sessions[session.id] = session
            while len(self._sessions) > self._capacity:
                self._sessions.popitem(last=False)
            return session

    def get(self, session_id: str) -> HistorySession:
        with self._lock:
            self._purge()
            try:
                session = self._sessions[session_id]
            except KeyError as error:
                raise SessionExpired("history session expired; restart listing") from error
            self._sessions.move_to_end(session_id)
            return session

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()

    def size(self) -> int:
        with self._lock:
            self._purge()
            return len(self._sessions)

    def _purge(self) -> None:
        expired = [identifier for identifier, session in self._sessions.items()
                   if session.expires_at <= self._clock.now()]
        for identifier in expired:
            del self._sessions[identifier]
