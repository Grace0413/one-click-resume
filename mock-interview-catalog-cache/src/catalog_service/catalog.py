"""Catalog loading and product maintenance."""

from .cache import CatalogCache
from .config import Config
from .errors import ProductUnavailable
from .models import CatalogView, PriceDetails, Product
from .repositories import ProductRepository
from .validation import normalize_currency, normalize_sku


class CatalogLoader:
    def __init__(self, products: ProductRepository, cache: CatalogCache, config: Config):
        self._products = products
        self._cache = cache
        self._config = config

    def load(self, sku: str, currency: str) -> CatalogView:
        key = (normalize_sku(sku), normalize_currency(currency, self._config))
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        product = self._products.get(key[0])
        price = dict(product.prices).get(key[1])
        if price is None:
            raise ProductUnavailable(f"{key[0]} is not priced in {key[1]}")
        view = CatalogView(key[0], product.name, product.category, key[1], product.active,
                           PriceDetails(price, price))
        self._cache.put(key, view)
        return view


class CatalogMaintenance:
    def __init__(self, products: ProductRepository, cache: CatalogCache):
        self._products = products
        self._cache = cache

    def update(self, product: Product):
        self._products.put(product)
        self._cache.invalidate_sku(normalize_sku(product.sku))
