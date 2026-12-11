import pytest

from atlas_search.cache import SnapshotCache
from atlas_search.errors import ExpiredCursor
from atlas_search.models import RankedCandidate


def test_cache_reuses_query_and_revision(clock):
    cache = SnapshotCache(clock, ttl=10, capacity=2)
    snapshot = cache.store('q', 1, (RankedCandidate('a', 1),))
    assert cache.lookup('q', 1) is snapshot
    assert cache.store('q', 1, ()) is snapshot
    assert cache.lookup('q', 2) is None
    assert cache.stats().hits == 1
    assert cache.stats().misses == 1


def test_snapshot_expires_at_deadline(clock):
    cache = SnapshotCache(clock, ttl=10, capacity=2)
    snapshot = cache.store('q', 1, ())
    clock.advance(9.9)
    assert cache.get(snapshot.id) is snapshot
    clock.advance(0.1)
    with pytest.raises(ExpiredCursor):
        cache.get(snapshot.id)
    assert cache.lookup('q', 1) is None


def test_cache_access_does_not_extend_ttl(clock):
    cache = SnapshotCache(clock, ttl=10, capacity=2)
    snapshot = cache.store('q', 1, ())
    clock.advance(9)
    cache.lookup('q', 1)
    clock.advance(2)
    with pytest.raises(ExpiredCursor):
        cache.get(snapshot.id)


def test_lru_eviction(clock):
    cache = SnapshotCache(clock, ttl=10, capacity=2)
    first = cache.store('one', 1, ())
    second = cache.store('two', 1, ())
    cache.get(first.id)
    cache.store('three', 1, ())
    assert cache.get(first.id) is first
    with pytest.raises(ExpiredCursor):
        cache.get(second.id)
    assert cache.stats().evictions == 1


def test_new_revision_does_not_remove_existing_snapshot(clock):
    cache = SnapshotCache(clock, ttl=10, capacity=3)
    old = cache.store('q', 1, (RankedCandidate('old', 2),))
    new = cache.store('q', 2, (RankedCandidate('new', 3),))
    assert cache.lookup('q', 2) is new
    assert cache.get(old.id) is old


def test_clear_invalidates_snapshots(clock):
    cache = SnapshotCache(clock, ttl=10, capacity=2)
    snapshot = cache.store('q', 1, ())
    cache.clear()
    assert cache.stats().size == 0
    with pytest.raises(ExpiredCursor):
        cache.get(snapshot.id)


def test_expiry_releases_capacity(clock):
    cache = SnapshotCache(clock, ttl=10, capacity=1)
    cache.store('old', 1, ())
    clock.advance(11)
    cache.store('new', 1, ())
    assert cache.stats().size == 1
    assert cache.stats().evictions == 0
