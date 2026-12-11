"""Adapt source records to a common activity stream."""

from typing import Protocol

from .models import Activity, Kind
from .repositories import MessageRepository, TicketRepository


def compact(text: str, max_length: int) -> str:
    value = " ".join(text.split())
    return value if len(value) <= max_length else value[:max_length - 1] + "…"


class ActivitySource(Protocol):
    def load(self, account_id: str) -> tuple[Activity, ...]: ...


class TicketSource:
    def __init__(self, repository: TicketRepository, summary_length: int):
        self._repository = repository
        self._summary_length = summary_length

    def load(self, account_id: str) -> tuple[Activity, ...]:
        return tuple(Activity(
            id="ticket:" + change.id,
            account_id=change.account_id,
            kind=Kind.TICKET,
            occurred_at=change.occurred_at,
            received_at=change.received_at,
            actor=change.actor,
            summary=compact(f"{change.ticket_id}: {change.action}", self._summary_length),
            internal=change.internal,
        ) for change in self._repository.for_account(account_id))


class MessageSource:
    def __init__(self, repository: MessageRepository, summary_length: int):
        self._repository = repository
        self._summary_length = summary_length

    def load(self, account_id: str) -> tuple[Activity, ...]:
        return tuple(Activity(
            id="message:" + message.id,
            account_id=message.account_id,
            kind=Kind.MESSAGE,
            occurred_at=message.occurred_at,
            received_at=message.received_at,
            actor=message.sender,
            summary=compact(message.body, self._summary_length),
            internal=message.internal,
        ) for message in self._repository.for_account(account_id))
