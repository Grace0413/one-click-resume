"""Immutable records passed between the application components."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Tuple


@dataclass(frozen=True)
class Recipient:
    """A registered destination and its current delivery preferences."""

    id: str
    address: str
    enabled: bool = True


@dataclass(frozen=True)
class Message:
    """The content of a notification; whitespace is preserved."""

    subject: str
    body: str


@dataclass(frozen=True)
class Delivery:
    """A successfully delivered notification recorded for audit purposes."""

    id: str
    recipient_id: str
    address: str
    message: Message
    provider_id: str
    created_at: datetime


@dataclass(frozen=True)
class BatchItem:
    """The outcome for one input position in a batch."""

    recipient_id: str
    delivery: Optional[Delivery] = None
    error: Optional[str] = None

    @property
    def succeeded(self) -> bool:
        return self.delivery is not None


@dataclass(frozen=True)
class BatchResult:
    """Ordered per-recipient outcomes; failed items do not stop the batch."""

    items: Tuple[BatchItem, ...]

    @property
    def success_count(self) -> int:
        return sum(item.succeeded for item in self.items)

    @property
    def failure_count(self) -> int:
        return len(self.items) - self.success_count
