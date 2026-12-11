"""Transport interface and a deterministic local implementation."""

from dataclasses import dataclass
from typing import List, Protocol, Set, Tuple

from .errors import DeliveryError
from .models import Message


class Transport(Protocol):
    def send(self, address: str, message: Message) -> str:
        """Deliver content and return the provider's receipt identifier."""
        ...


@dataclass(frozen=True)
class SentMessage:
    provider_id: str
    address: str
    message: Message


class MemoryTransport:
    """Records sends without network access.

    fail_for() configures persistent failures by destination. recover() clears
    that configuration. Attempts include failures, while sent contains only
    successfully delivered messages.
    """

    def __init__(self) -> None:
        self._sent: List[SentMessage] = []
        self._failing: Set[str] = set()
        self._attempts = 0

    def send(self, address: str, message: Message) -> str:
        self._attempts += 1
        if address in self._failing:
            raise DeliveryError(f"delivery rejected for {address}")
        provider_id = f"receipt-{len(self._sent) + 1}"
        self._sent.append(SentMessage(provider_id, address, message))
        return provider_id

    def fail_for(self, address: str) -> None:
        self._failing.add(address)

    def recover(self, address: str) -> None:
        self._failing.discard(address)

    @property
    def sent(self) -> Tuple[SentMessage, ...]:
        return tuple(self._sent)

    @property
    def attempts(self) -> int:
        return self._attempts
