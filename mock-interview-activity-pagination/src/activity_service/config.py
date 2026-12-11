"""Startup configuration."""

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Config:
    default_limit: int = 10
    max_limit: int = 100
    session_ttl: float = 300
    session_capacity: int = 64
    token_secret: str = "local-activity-secret"
    max_summary_length: int = 160

    def __post_init__(self):
        if not 1 <= self.default_limit <= self.max_limit:
            raise ValueError("default limit must fit maximum limit")
        if self.session_ttl <= 0 or self.session_capacity < 1:
            raise ValueError("sessions require positive capacity and TTL")
        if not self.token_secret or self.max_summary_length < 10:
            raise ValueError("token secret and summary length are required")

    @classmethod
    def from_env(cls):
        return cls(
            default_limit=int(os.getenv("ACTIVITY_DEFAULT_LIMIT", "10")),
            max_limit=int(os.getenv("ACTIVITY_MAX_LIMIT", "100")),
            session_ttl=float(os.getenv("ACTIVITY_SESSION_TTL", "300")),
            session_capacity=int(os.getenv("ACTIVITY_SESSION_CAPACITY", "64")),
            token_secret=os.getenv("ACTIVITY_TOKEN_SECRET", "local-activity-secret"),
        )
