"""Build a priced response from a catalog view and promotion plan."""

from copy import copy

from .models import CatalogView, NormalizedQuote, QuoteResponse, PriceDetails, Adjustment
from .promotions import PromotionPlan


class QuoteBuilder:
    def build(self, catalog: CatalogView, request: NormalizedQuote,
              plan: PromotionPlan) -> QuoteResponse:
        # working = copy(catalog)
        adjustments_copy = []
        for ad in catalog.price.adjustments:
            adjustments_copy.append(Adjustment(ad.code, ad.percent))
        price_copy = PriceDetails(catalog.price.catalog_cents, catalog.price.unit_cents, adjustments_copy)
        working = CatalogView(catalog.sku, catalog.name, catalog.category, catalog.currency, catalog.active, price_copy)
        discount_cents = working.price.unit_cents * plan.percent // 100
        working.price.unit_cents -= discount_cents
        working.price.adjustments.extend(plan.adjustments)
        return QuoteResponse(
            sku=working.sku,
            name=working.name,
            customer_id=request.customer_id,
            quantity=request.quantity,
            currency=working.currency,
            catalog_cents=working.price.catalog_cents,
            unit_cents=working.price.unit_cents,
            total_cents=working.price.unit_cents * request.quantity,
            adjustments=tuple(working.price.adjustments),
        )
