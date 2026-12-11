"""Application composition and demonstration data."""

from dataclasses import dataclass
from typing import Iterable

from .cache import CatalogCache
from .catalog import CatalogLoader, CatalogMaintenance
from .clock import Clock, SystemClock
from .config import Config
from .models import Customer, Product
from .pricing import QuoteBuilder
from .promotions import Coupon, PromotionPolicy
from .repositories import MemoryCustomerRepository, MemoryProductRepository
from .service import QuoteService


@dataclass(frozen=True)
class Application:
    service: QuoteService
    maintenance: CatalogMaintenance
    products: MemoryProductRepository
    customers: MemoryCustomerRepository
    cache: CatalogCache


def build_application(products: Iterable[Product], customers: Iterable[Customer],
                      config: Config | None = None, clock: Clock | None = None,
                      coupons: tuple[Coupon, ...] | None = None) -> Application:
    settings = config or Config()
    product_store = MemoryProductRepository(products)
    customer_store = MemoryCustomerRepository(customers)
    cache = CatalogCache(clock or SystemClock(), settings.cache_ttl, settings.cache_capacity)
    offers = coupons if coupons is not None else (
        Coupon("WELCOME", 5), Coupon("BULK", 8, minimum_quantity=5),
        Coupon("DESK", 7, categories=frozenset({"office"})),
    )
    service = QuoteService(CatalogLoader(product_store, cache, settings), customer_store,
                           PromotionPolicy(settings, offers), QuoteBuilder(), settings)
    return Application(service, CatalogMaintenance(product_store, cache), product_store,
                       customer_store, cache)


def demo_application(config: Config | None = None) -> Application:
    products = [
        Product("NOTEBOOK", "Paper notebook", "office", (("USD", 1000), ("EUR", 900))),
        Product("MUG", "Travel mug", "home", (("USD", 2500), ("EUR", 2300))),
        Product("PEN", "Blue pen", "office", (("USD", 199),)),
        Product("SAMPLE", "Sample pack", "office", (("USD", 0),)),
        Product("ARCHIVE", "Discontinued organizer", "office", (("USD", 1500),), False),
    ]
    customers = [Customer("guest"), Customer("member", member=True),
                 Customer("other-member", member=True), Customer("disabled", active=False)]
    return build_application(products, customers, config)
