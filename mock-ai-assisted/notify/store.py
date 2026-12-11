"""In-memory application storage, intended for one process."""

from dataclasses import replace
from datetime import datetime
from typing import Dict, Optional, Tuple

from .errors import NotFoundError, ValidationError
from .models import Delivery, Recipient
from .validation import validate_address, validate_identifier, validate_limit


class MemoryStore:
    """Owns recipient records and the append-only delivery history.

    Returned records are immutable. Delivery history is maintained in insertion
    order, even if an injected clock produces identical timestamps.
    """

    def __init__(self) -> None:
        self._recipients: Dict[str, Recipient] = {}
        self._deliveries: Dict[str, Delivery] = {}
        self._idempotency_keys: Dict[str, Tuple[str, datetime]] = {}

    def add_recipient(self, recipient: Recipient) -> Recipient:
        validate_identifier(recipient.id)
        validate_address(recipient.address)
        if not isinstance(recipient.enabled, bool):
            raise ValidationError("enabled must be a boolean")
        if recipient.id in self._recipients:
            raise ValidationError(f"recipient already exists: {recipient.id}")
        self._recipients[recipient.id] = recipient
        return recipient

    def get_recipient(self, recipient_id: str) -> Recipient:
        validate_identifier(recipient_id)
        try:
            return self._recipients[recipient_id]
        except KeyError:
            raise NotFoundError(f"recipient not found: {recipient_id}") from None

    def set_enabled(self, recipient_id: str, enabled: bool) -> Recipient:
        if not isinstance(enabled, bool):
            raise ValidationError("enabled must be a boolean")
        recipient = replace(self.get_recipient(recipient_id), enabled=enabled)
        self._recipients[recipient_id] = recipient
        return recipient

    def update_address(self, recipient_id: str, address: str) -> Recipient:
        validate_address(address)
        recipient = replace(self.get_recipient(recipient_id), address=address)
        self._recipients[recipient_id] = recipient
        return recipient

    def list_recipients(self, enabled_only: bool = False) -> Tuple[Recipient, ...]:
        records = self._recipients.values()
        return tuple(r for r in records if not enabled_only or r.enabled)

    def save_delivery(
        self, delivery: Delivery, idempotency_key: Optional[str] = None,
        expires_at: Optional[datetime] = None,
    ) -> Delivery:
        if delivery.id in self._deliveries:
            raise ValidationError(f"delivery already exists: {delivery.id}")
        if idempotency_key is not None and expires_at is None:
            raise ValidationError("expires_at is required for a keyed delivery")
        self._deliveries[delivery.id] = delivery
        if idempotency_key is not None:
            self._idempotency_keys[idempotency_key] = (delivery.id, expires_at)
        return delivery

    def get_delivery(self, delivery_id: str) -> Delivery:
        try:
            return self._deliveries[delivery_id]
        except KeyError:
            raise NotFoundError(f"delivery not found: {delivery_id}") from None

    def list_deliveries(
        self,
        recipient_id: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> Tuple[Delivery, ...]:
        """Return newest first, optionally filtered and limited."""
        if limit is not None:
            validate_limit(limit)
        rows = tuple(
            d for d in reversed(tuple(self._deliveries.values()))
            if recipient_id is None or d.recipient_id == recipient_id
        )
        return rows if limit is None else rows[:limit]

    @property
    def delivery_count(self) -> int:
        return len(self._deliveries)
