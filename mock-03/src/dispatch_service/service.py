from .catalog import ServiceCatalog
from .models import Quote, QuoteRequest
from .policies import CheckoutPolicy
from .pricing import calculate


class QuoteService:
    def __init__(self, catalog: ServiceCatalog, policy: CheckoutPolicy):
        self._catalog = catalog
        self._policy = policy

    def quote(self, request: QuoteRequest) -> Quote:
        plan = self._catalog.get(request.service)
        self._policy.apply(plan, request)
        return calculate(plan, request.weight_grams)
