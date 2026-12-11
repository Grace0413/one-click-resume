"""Bounded snapshots shared by equivalent text searches."""

from collections import OrderedDict
from dataclasses import dataclass
from threading import RLock
from uuid import uuid4

from .clock import Clock
from .errors import ExpiredCursor
from .models import RankedCandidate


@dataclass(frozen=True)
class SearchSnapshot:
    id: str
    fingerprint: str
    revision: int
    created_at: float
    expires_at: float
    candidates: tuple[RankedCandidate, ...]


@dataclass(frozen=True)
class CacheStats:
    hits: int
    misses: int
    evictions: int
    size: int


class SnapshotCache:
    def __init__(self, clock: Clock, ttl: float, capacity: int) -> None:
        if ttl <= 0 or capacity < 1:
            raise ValueError("cache requires positive TTL and capacity")
        self._clock = clock
        self._ttl = ttl
        self._capacity = capacity
        self._lock = RLock()
        self._snapshots: OrderedDict[str, SearchSnapshot] = OrderedDict()
        self._keys: dict[tuple[str, int], str] = {}
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def lookup(self, fingerprint: str, revision: int) -> SearchSnapshot | None:
        with self._lock:
            self._purge_expired()
            snapshot_id = self._keys.get((fingerprint, revision))
            if snapshot_id is None:
                self._misses += 1
                return None
            self._hits += 1
            self._snapshots.move_to_end(snapshot_id)
            return self._snapshots[snapshot_id]

    def get(self, snapshot_id: str) -> SearchSnapshot:
        with self._lock:
            self._purge_expired()
            if snapshot_id not in self._snapshots:
                raise ExpiredCursor("search snapshot is no longer available; restart search")
            self._snapshots.move_to_end(snapshot_id)
            return self._snapshots[snapshot_id]

    def store(self, fingerprint: str, revision: int,
              candidates: tuple[RankedCandidate, ...]) -> SearchSnapshot:
        with self._lock:
            self._purge_expired()
            existing_id = self._keys.get((fingerprint, revision))
            if existing_id is not None:
                self._snapshots.move_to_end(existing_id)
                return self._snapshots[existing_id]
            now = self._clock.now()
            snapshot = SearchSnapshot(uuid4().hex, fingerprint, revision, now,
                                      now + self._ttl, tuple(candidates))
            self._snapshots[snapshot.id] = snapshot
            self._keys[(fingerprint, revision)] = snapshot.id
            while len(self._snapshots) > self._capacity:
                oldest = next(iter(self._snapshots))
                self._remove(oldest)
                self._evictions += 1
            return snapshot

    def stats(self) -> CacheStats:
        with self._lock:
            self._purge_expired()
            return CacheStats(self._hits, self._misses, self._evictions,
                              len(self._snapshots))

    def clear(self) -> None:
        with self._lock:
            self._snapshots.clear()
            self._keys.clear()

    def _purge_expired(self) -> None:
        now = self._clock.now()
        expired = [key for key, snapshot in self._snapshots.items()
                   if snapshot.expires_at <= now]
        for key in expired:
            self._remove(key)

    def _remove(self, snapshot_id: str) -> None:
        snapshot = self._snapshots.pop(snapshot_id)
        key = (snapshot.fingerprint, snapshot.revision)
        if self._keys.get(key) == snapshot_id:
            del self._keys[key]
