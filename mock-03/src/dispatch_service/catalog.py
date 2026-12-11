from dataclasses import replace

from .models import ServicePlan


class ServiceCatalog:
    def __init__(self, plans: list[ServicePlan]):
        self._plans = {plan.code: plan for plan in plans}

    def get(self, code: str) -> ServicePlan:
        try:
            plan = self._plans[code]
        except KeyError:
            raise ValueError(f"Unknown service: {code}") from None
        return replace(plan)

    def codes(self) -> tuple[str, ...]:
        return tuple(sorted(self._plans))
