"""Catalog records, working views, and API records."""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    category: str
    prices: tuple[tuple[str, int], ...]
    active: bool = True

    def __post_init__(self):
        if not self.sku or not self.name or not self.category:
            raise ValueError("product identifiers and names are required")
        codes = [code for code, _ in self.prices]
        if len(set(codes)) != len(codes):
            raise ValueError("duplicate price currencies")
        if any(isinstance(price, bool) or not isinstance(price, int) or price < 0
               for _, price in self.prices):
            raise ValueError("prices must be nonnegative integer cents")


@dataclass(frozen=True)
class Customer:
    id: str
    member: bool = False
    active: bool = True


@dataclass(frozen=True)
class Adjustment:
    code: str
    percent: int

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "percent": self.percent}


@dataclass
class PriceDetails:
    catalog_cents: int
    unit_cents: int
    adjustments: list[Adjustment] = field(default_factory=list)


@dataclass
class CatalogView:
    sku: str
    name: str
    category: str
    currency: str
    active: bool
    price: PriceDetails


@dataclass(frozen=True)
class QuoteRequest:
    sku: str
    customer_id: str
    quantity: int = 1
    currency: str = "USD"
    coupon: str | None = None


@dataclass(frozen=True)
class QuoteResponse:
    sku: str
    name: str
    customer_id: str
    quantity: int
    currency: str
    catalog_cents: int
    unit_cents: int
    total_cents: int
    adjustments: tuple[Adjustment, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sku": self.sku,
            "name": self.name,
            "customer_id": self.customer_id,
            "quantity": self.quantity,
            "currency": self.currency,
            "catalog_cents": self.catalog_cents,
            "unit_cents": self.unit_cents,
            "total_cents": self.total_cents,
            "adjustments": [value.to_dict() for value in self.adjustments],
        }


@dataclass(frozen=True)
class NormalizedQuote:
    sku: str
    customer_id: str
    quantity: int
    currency: str
    coupon: str | None
