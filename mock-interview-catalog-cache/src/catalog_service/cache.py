"""Bounded TTL cache for catalog views."""

from collections import OrderedDict
from dataclasses import dataclass
from threading import RLock

from .clock import Clock
from .models import CatalogView

CacheKey = tuple[str, str]


@dataclass(frozen=True)
class CacheEntry:
    value: CatalogView
    expires_at: float


@dataclass(frozen=True)
class CacheStats:
    hits: int
    misses: int
    evictions: int
    size: int


class CatalogCache:
    def __init__(self, clock: Clock, ttl: float, capacity: int):
        if ttl <= 0 or capacity < 1:
            raise ValueError("cache requires positive TTL and capacity")
        self._clock = clock
        self._ttl = ttl
        self._capacity = capacity
        self._lock = RLock()
        self._entries: OrderedDict[CacheKey, CacheEntry] = OrderedDict()
        self._hits = 0
        self._misses = 0
        self._evictions = 0

    def get(self, key: CacheKey) -> CatalogView | None:
        with self._lock:
            self._purge()
            entry = self._entries.get(key)
            if entry is None:
                self._misses += 1
                return None
            self._hits += 1
            self._entries.move_to_end(key)
            return entry.value

    def put(self, key: CacheKey, value: CatalogView):
        with self._lock:
            self._purge()
            self._entries[key] = CacheEntry(value, self._clock.now() + self._ttl)
            self._entries.move_to_end(key)
            while len(self._entries) > self._capacity:
                self._entries.popitem(last=False)
                self._evictions += 1

    def invalidate_sku(self, sku: str):
        with self._lock:
            keys = [key for key in self._entries if key[0] == sku]
            for key in keys:
                del self._entries[key]

    def clear(self):
        with self._lock:
            self._entries.clear()

    def stats(self) -> CacheStats:
        with self._lock:
            self._purge()
            return CacheStats(self._hits, self._misses, self._evictions, len(self._entries))

    def _purge(self):
        expired = [key for key, entry in self._entries.items()
                   if entry.expires_at <= self._clock.now()]
        for key in expired:
            del self._entries[key]
