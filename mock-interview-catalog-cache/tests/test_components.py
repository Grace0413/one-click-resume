import pytest
from catalog_service.cache import CatalogCache
from catalog_service.config import Config
from catalog_service.models import CatalogView, PriceDetails, Product
from catalog_service.repositories import MemoryProductRepository


def view(sku='A'):
    return CatalogView(sku, 'Product', 'office', 'USD', True, PriceDetails(1000, 1000))


def test_cache_stats(clock):
    cache = CatalogCache(clock, 10, 2)
    assert cache.get(('A', 'USD')) is None
    cache.put(('A', 'USD'), view())
    assert cache.get(('A', 'USD')).name == 'Product'
    stats = cache.stats()
    assert (stats.hits, stats.misses, stats.size) == (1, 1, 1)


def test_expiry_deadline(clock):
    cache = CatalogCache(clock, 10, 2)
    cache.put(('A', 'USD'), view())
    clock.advance(9)
    assert cache.get(('A', 'USD')) is not None
    clock.advance(1)
    assert cache.get(('A', 'USD')) is None


def test_hits_do_not_extend_ttl(clock):
    cache = CatalogCache(clock, 10, 2)
    cache.put(('A', 'USD'), view())
    clock.advance(9)
    cache.get(('A', 'USD'))
    clock.advance(2)
    assert cache.stats().size == 0


def test_lru(clock):
    cache = CatalogCache(clock, 10, 2)
    cache.put(('A', 'USD'), view('A'))
    cache.put(('B', 'USD'), view('B'))
    cache.get(('A', 'USD'))
    cache.put(('C', 'USD'), view('C'))
    assert cache.get(('B', 'USD')) is None
    assert cache.get(('A', 'USD')) is not None
    assert cache.stats().evictions == 1


def test_invalidation(clock):
    cache = CatalogCache(clock, 10, 3)
    cache.put(('A', 'USD'), view())
    cache.put(('A', 'EUR'), view())
    cache.put(('B', 'USD'), view('B'))
    cache.invalidate_sku('A')
    assert cache.get(('A', 'USD')) is None
    assert cache.get(('A', 'EUR')) is None
    assert cache.get(('B', 'USD')) is not None
    cache.clear()
    assert cache.stats().size == 0


def test_repository_keys():
    product = Product('a', 'Product', 'office', (('USD', 1000),))
    store = MemoryProductRepository([product])
    assert store.get(' A ') == product
    assert store.reads == 1


@pytest.mark.parametrize('prices', [(('USD', -1),), (('USD', True),),
                                   (('USD', 1.5),), (('USD', 1), ('USD', 2))])
def test_invalid_prices(prices):
    with pytest.raises(ValueError):
        Product('A', 'Product', 'office', prices)


@pytest.mark.parametrize('settings', [
    {'cache_ttl': 0}, {'cache_capacity': 0}, {'max_quantity': 0},
    {'member_percent': 40}, {'supported_currencies': ()},
])
def test_invalid_config(settings):
    with pytest.raises(ValueError):
        Config(**settings)
