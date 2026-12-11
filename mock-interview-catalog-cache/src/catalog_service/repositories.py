"""Storage interfaces and in-memory adapters."""

from threading import RLock
from typing import Iterable, Protocol

from .errors import CustomerNotFound, ProductNotFound
from .models import Customer, Product
from .validation import normalize_sku


class ProductRepository(Protocol):
    def get(self, sku: str) -> Product: ...
    def put(self, product: Product) -> None: ...


class CustomerRepository(Protocol):
    def get(self, customer_id: str) -> Customer: ...


class MemoryProductRepository:
    def __init__(self, products: Iterable[Product] = ()):
        self._lock = RLock()
        self._products = {normalize_sku(product.sku): product for product in products}
        self._reads = 0

    def get(self, sku: str) -> Product:
        key = normalize_sku(sku)
        with self._lock:
            self._reads += 1
            try:
                return self._products[key]
            except KeyError as error:
                raise ProductNotFound(f"unknown product: {key}") from error

    def put(self, product: Product) -> None:
        with self._lock:
            self._products[normalize_sku(product.sku)] = product

    @property
    def reads(self) -> int:
        with self._lock:
            return self._reads


class MemoryCustomerRepository:
    def __init__(self, customers: Iterable[Customer] = ()):
        self._customers = {customer.id: customer for customer in customers}

    def get(self, customer_id: str) -> Customer:
        try:
            return self._customers[customer_id]
        except KeyError as error:
            raise CustomerNotFound(f"unknown customer: {customer_id}") from error

    def put(self, customer: Customer):
        self._customers[customer.id] = customer
