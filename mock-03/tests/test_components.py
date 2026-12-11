from dispatch_service.catalog import ServiceCatalog
from dispatch_service.models import Adjustment, ServicePlan
from dispatch_service.pricing import calculate
from dispatch_service.validation import parse_request


def test_catalog_codes():
    catalog = ServiceCatalog([ServicePlan("z", 100, 50), ServicePlan("a", 100, 50)])
    assert catalog.codes() == ("a", "z")


def test_catalog_plan_values():
    catalog = ServiceCatalog([ServicePlan("standard", 500, 200)])
    plan = catalog.get("standard")
    plan.base_cents = 999
    assert catalog.get("standard").base_cents == 500


def test_pricing_preserves_adjustment_order():
    plan = ServicePlan("express", 1000, 200, [
        Adjustment("handling", 150), Adjustment("delivery_credit", -100)
    ])
    quote = calculate(plan, 1001)
    assert quote.total_cents == 1450
    assert [item.code for item in quote.adjustments] == ["handling", "delivery_credit"]


def test_request_defaults():
    request = parse_request({"service": " standard ", "weight_grams": 1000})
    assert request.service == "standard"
    assert request.credit_cents == 0
