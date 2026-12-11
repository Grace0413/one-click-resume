"""Validated deployment settings."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Config:
    cache_ttl: float = 60
    cache_capacity: int = 128
    max_quantity: int = 100
    member_percent: int = 10
    max_discount_percent: int = 30
    supported_currencies: tuple[str, ...] = ("USD", "EUR")

    def __post_init__(self):
        if self.cache_ttl <= 0 or self.cache_capacity < 1:
            raise ValueError("cache TTL and capacity must be positive")
        if self.max_quantity < 1:
            raise ValueError("maximum quantity must be positive")
        if not 0 <= self.member_percent <= self.max_discount_percent <= 100:
            raise ValueError("discount settings must be ordered within 0..100")
        if not self.supported_currencies:
            raise ValueError("at least one currency must be configured")
        if len(set(self.supported_currencies)) != len(self.supported_currencies):
            raise ValueError("currencies must be unique")
        if any(len(value) != 3 or value != value.upper()
               for value in self.supported_currencies):
            raise ValueError("currencies must be uppercase three-letter codes")

    @classmethod
    def from_env(cls):
        return cls(
            cache_ttl=float(os.getenv("CATALOG_CACHE_TTL", "60")),
            cache_capacity=int(os.getenv("CATALOG_CACHE_CAPACITY", "128")),
            max_quantity=int(os.getenv("CATALOG_MAX_QUANTITY", "100")),
        )
