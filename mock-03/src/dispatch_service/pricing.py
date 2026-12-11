from .models import Quote, ServicePlan


def calculate(plan: ServicePlan, weight_grams: int) -> Quote:
    kilograms = (weight_grams + 999) // 1000
    subtotal = plan.base_cents + kilograms * plan.per_kg_cents
    adjustments = tuple(plan.adjustments)
    total = max(0, subtotal + sum(item.amount_cents for item in adjustments))
    return Quote(plan.code, subtotal, total, adjustments)
