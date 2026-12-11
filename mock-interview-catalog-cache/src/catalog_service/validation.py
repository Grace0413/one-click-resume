"""Canonical catalog identifiers and request validation."""

import re
from .config import Config
from .errors import InvalidRequest
from .models import NormalizedQuote, QuoteRequest

_SKU = re.compile(r"[A-Z0-9][A-Z0-9_-]{0,39}")


def normalize_sku(value: str) -> str:
    if not isinstance(value, str):
        raise InvalidRequest("SKU must be a string")
    result = value.strip().upper()
    if not _SKU.fullmatch(result):
        raise InvalidRequest("invalid SKU")
    return result


def normalize_currency(value: str, config: Config) -> str:
    if not isinstance(value, str):
        raise InvalidRequest("currency must be a string")
    result = value.strip().upper()
    if result not in config.supported_currencies:
        raise InvalidRequest("unsupported currency")
    return result


def normalize_request(request: QuoteRequest, config: Config) -> NormalizedQuote:
    sku = normalize_sku(request.sku)
    currency = normalize_currency(request.currency, config)
    if not isinstance(request.customer_id, str) or not request.customer_id.strip():
        raise InvalidRequest("customer is required")
    quantity = request.quantity
    if isinstance(quantity, bool) or not isinstance(quantity, int):
        raise InvalidRequest("quantity must be an integer")
    if not 1 <= quantity <= config.max_quantity:
        raise InvalidRequest(f"quantity must be between 1 and {config.max_quantity}")
    coupon = request.coupon
    if coupon is not None:
        if not isinstance(coupon, str):
            raise InvalidRequest("coupon must be a string")
        coupon = coupon.strip().upper() or None
    return NormalizedQuote(sku, request.customer_id.strip(), quantity, currency, coupon)
