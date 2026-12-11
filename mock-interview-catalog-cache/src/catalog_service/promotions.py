"""Evaluate advertised customer and coupon offers."""

from dataclasses import dataclass

from .config import Config
from .errors import InvalidRequest
from .models import Adjustment, Customer, NormalizedQuote


@dataclass(frozen=True)
class Coupon:
    code: str
    percent: int
    minimum_quantity: int = 1
    categories: frozenset[str] = frozenset()

    def __post_init__(self):
        if not self.code or not 0 <= self.percent <= 100 or self.minimum_quantity < 1:
            raise ValueError("invalid coupon definition")

    def applies(self, category: str, quantity: int) -> bool:
        return quantity >= self.minimum_quantity and (
            not self.categories or category in self.categories)


@dataclass(frozen=True)
class PromotionPlan:
    adjustments: tuple[Adjustment, ...]
    percent: int


class PromotionPolicy:
    def __init__(self, config: Config, coupons: tuple[Coupon, ...]):
        self._config = config
        self._coupons = {coupon.code: coupon for coupon in coupons}

    def evaluate(self, customer: Customer, request: NormalizedQuote,
                 category: str) -> PromotionPlan:
        adjustments: list[Adjustment] = []
        if customer.member and self._config.member_percent:
            adjustments.append(Adjustment("MEMBER", self._config.member_percent))
        if request.coupon is not None:
            coupon = self._coupons.get(request.coupon)
            if coupon is None:
                raise InvalidRequest("unknown coupon")
            if coupon.applies(category, request.quantity) and coupon.percent:
                adjustments.append(Adjustment(coupon.code, coupon.percent))
        percent = min(sum(value.percent for value in adjustments),
                      self._config.max_discount_percent)
        return PromotionPlan(tuple(adjustments), percent)
