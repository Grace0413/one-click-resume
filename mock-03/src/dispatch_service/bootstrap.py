from .api import Application
from .catalog import ServiceCatalog
from .models import Adjustment, ServicePlan
from .policies import CheckoutPolicy
from .service import QuoteService


def create_application() -> Application:
    catalog = ServiceCatalog([
        ServicePlan("standard", 500, 200),
        ServicePlan("express", 1000, 200, [Adjustment("handling", 150)]),
    ])
    return Application(QuoteService(catalog, CheckoutPolicy()))
