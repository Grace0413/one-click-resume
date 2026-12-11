from .models import Adjustment, QuoteRequest, ServicePlan


class CheckoutPolicy:
    def apply(self, plan: ServicePlan, request: QuoteRequest) -> None:
        if request.credit_cents:
            plan.adjustments.append(
                Adjustment("delivery_credit", -request.credit_cents)
            )
