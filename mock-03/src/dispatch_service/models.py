from dataclasses import dataclass, field


@dataclass(frozen=True)
class Adjustment:
    code: str
    amount_cents: int


@dataclass
class ServicePlan:
    code: str
    base_cents: int
    per_kg_cents: int
    adjustments: list[Adjustment] = field(default_factory=list)


@dataclass(frozen=True)
class QuoteRequest:
    service: str
    weight_grams: int
    credit_cents: int = 0


@dataclass(frozen=True)
class Quote:
    service: str
    subtotal_cents: int
    total_cents: int
    adjustments: tuple[Adjustment, ...]
