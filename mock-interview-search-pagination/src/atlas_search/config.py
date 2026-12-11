"""Validated service configuration."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class SearchConfig:
    default_page_size: int = 10
    max_page_size: int = 50
    max_query_length: int = 200
    snapshot_ttl_seconds: float = 120.0
    cache_capacity: int = 128
    title_weight: float = 4.0
    body_weight: float = 1.0
    tag_weight: float = 2.0
    popularity_weight: float = 0.01
    cursor_secret: str = "local-development-secret"

    def __post_init__(self) -> None:
        if not 1 <= self.default_page_size <= self.max_page_size:
            raise ValueError("default page size must fit the configured maximum")
        if self.max_query_length < 1:
            raise ValueError("maximum query length must be positive")
        if self.snapshot_ttl_seconds <= 0 or self.cache_capacity < 1:
            raise ValueError("snapshot cache requires positive TTL and capacity")
        weights = (self.title_weight, self.body_weight, self.tag_weight,
                   self.popularity_weight)
        if any(weight < 0 for weight in weights):
            raise ValueError("ranking weights cannot be negative")
        if not self.cursor_secret:
            raise ValueError("cursor secret cannot be empty")

    @classmethod
    def from_env(cls) -> "SearchConfig":
        """Read deployment settings; malformed values fail at startup."""
        return cls(
            default_page_size=int(os.getenv("ATLAS_PAGE_SIZE", "10")),
            max_page_size=int(os.getenv("ATLAS_MAX_PAGE_SIZE", "50")),
            snapshot_ttl_seconds=float(os.getenv("ATLAS_SNAPSHOT_TTL", "120")),
            cache_capacity=int(os.getenv("ATLAS_CACHE_CAPACITY", "128")),
            cursor_secret=os.getenv("ATLAS_CURSOR_SECRET", "local-development-secret"),
        )
