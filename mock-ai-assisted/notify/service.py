"""Application operations for synchronous notification delivery."""

from datetime import datetime, timedelta, timezone
from math import isfinite
from typing import Callable, Iterable, Optional, Union
from uuid import uuid4

from .errors import NotificationError, ValidationError
from .models import BatchItem, BatchResult, Delivery, Message
from .store import MemoryStore
from .transport import Transport
from .validation import validate_message


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def new_delivery_id() -> str:
    return str(uuid4())


class NotificationService:
    """Coordinates validation, transport delivery, and audit history.

    The caller owns the store and transport and may share them with other
    application components. The service is synchronous and does not retry
    provider failures automatically.
    """

    def __init__(
        self,
        store: MemoryStore,
        transport: Transport,
        clock: Callable[[], datetime] = utc_now,
        id_factory: Callable[[], str] = new_delivery_id,
        idempotency_ttl_seconds: Union[int, float] = 60,
    ) -> None:
        if (
            isinstance(idempotency_ttl_seconds, bool)
            or not isinstance(idempotency_ttl_seconds, (int, float))
            or idempotency_ttl_seconds <= 0
            or not isfinite(idempotency_ttl_seconds)
        ):
            raise ValidationError("idempotency_ttl_seconds must be a positive finite number")
        self.store = store
        self.transport = transport
        self.clock = clock
        self.id_factory = id_factory
        self.idempotency_ttl_seconds = idempotency_ttl_seconds

    def send(self, recipient_id: str, message: Message, idempotency_key: Optional[str] = None) -> Delivery:
        """Deliver to an enabled recipient and record a successful send.

        Validation and provider errors propagate to the caller. A failed
        provider send does not create a delivery history record.
        """
        validate_message(message)
        if idempotency_key is not None:
            if not isinstance(idempotency_key, str) or not idempotency_key.strip():
                raise ValidationError("idempotency_key must be a nonblank string")
        recipient = self.store.get_recipient(recipient_id)
        if not recipient.enabled:
            raise ValidationError(f"recipient is disabled: {recipient_id}")

        if idempotency_key is not None and idempotency_key in self.store._idempotency_keys:
            delivery_id, expires_at = self.store._idempotency_keys[idempotency_key]
            if self.clock() < expires_at:
                existing = self.store.get_delivery(delivery_id)
                if existing.recipient_id != recipient_id or existing.message != message:
                    raise ValidationError("idempotency key reused with a different request")
                return existing

        provider_id = self.transport.send(recipient.address, message)
        delivery = Delivery(
            id=self.id_factory(),
            recipient_id=recipient.id,
            address=recipient.address,
            message=message,
            provider_id=provider_id,
            created_at=self.clock(),
        )
        expires_at = None
        if idempotency_key is not None:
            expires_at = delivery.created_at + timedelta(seconds=self.idempotency_ttl_seconds)
        return self.store.save_delivery(
            delivery, idempotency_key=idempotency_key, expires_at=expires_at,
        )

    def send_many(self, recipient_ids: Iterable[str], message: Message) -> BatchResult:
        """Send independently to each input, preserving order and duplicates.

        Invalid shared content rejects the entire operation before any sends.
        Expected application errors for individual recipients are collected.
        Unexpected programming or infrastructure exceptions propagate.
        """
        validate_message(message)
        outcomes = []
        for recipient_id in recipient_ids:
            try:
                delivery = self.send(recipient_id, message)
            except NotificationError as exc:
                outcomes.append(BatchItem(recipient_id, error=str(exc)))
            else:
                outcomes.append(BatchItem(recipient_id, delivery=delivery))
        return BatchResult(tuple(outcomes))

    def history(
        self, recipient_id: Optional[str] = None, limit: Optional[int] = None,
    ):
        """Read delivery history without triggering provider operations."""
        return self.store.list_deliveries(recipient_id, limit)
