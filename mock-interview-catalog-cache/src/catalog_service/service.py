"""Quote request orchestration."""

from .catalog import CatalogLoader
from .config import Config
from .errors import InvalidRequest, ProductUnavailable
from .models import QuoteRequest, QuoteResponse
from .pricing import QuoteBuilder
from .promotions import PromotionPolicy
from .repositories import CustomerRepository
from .validation import normalize_request


class QuoteService:
    def __init__(self, catalog: CatalogLoader, customers: CustomerRepository,
                 promotions: PromotionPolicy, builder: QuoteBuilder, config: Config):
        self._catalog = catalog
        self._customers = customers
        self._promotions = promotions
        self._builder = builder
        self._config = config

    def quote(self, request: QuoteRequest) -> QuoteResponse:
        normalized = normalize_request(request, self._config)
        customer = self._customers.get(normalized.customer_id)
        if not customer.active:
            raise InvalidRequest("customer is inactive")
        catalog = self._catalog.load(normalized.sku, normalized.currency)
        if not catalog.active:
            raise ProductUnavailable("product is inactive")
        plan = self._promotions.evaluate(customer, normalized, catalog.category)
        return self._builder.build(catalog, normalized, plan)
