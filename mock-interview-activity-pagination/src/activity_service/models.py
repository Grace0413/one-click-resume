"""Records shared between adapters, storage, and orchestration."""

from dataclasses import dataclass
from enum import Enum
from typing import Any


class Kind(str, Enum):
    TICKET = "ticket"
    MESSAGE = "message"


@dataclass(frozen=True)
class Account:
    id: str
    name: str
    active: bool = True


@dataclass(frozen=True)
class TicketChange:
    id: str
    account_id: str
    occurred_at: int
    received_at: int
    ticket_id: str
    actor: str
    action: str
    internal: bool = False

    def __post_init__(self):
        if not self.id or not self.account_id or not self.ticket_id:
            raise ValueError("ticket change identifiers are required")
        if self.occurred_at < 0 or self.received_at < 0:
            raise ValueError("timestamps cannot be negative")


@dataclass(frozen=True)
class CustomerMessage:
    id: str
    account_id: str
    occurred_at: int
    received_at: int
    sender: str
    body: str
    internal: bool = False

    def __post_init__(self):
        if not self.id or not self.account_id or not self.sender:
            raise ValueError("message identifiers and sender are required")
        if self.occurred_at < 0 or self.received_at < 0:
            raise ValueError("timestamps cannot be negative")


@dataclass(frozen=True)
class Activity:
    id: str
    account_id: str
    kind: Kind
    occurred_at: int
    received_at: int
    actor: str
    summary: str
    internal: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind.value,
            "occurred_at": self.occurred_at,
            "actor": self.actor,
            "summary": self.summary,
        }


@dataclass(frozen=True)
class ListRequest:
    account_id: str
    limit: int | None = None
    token: str | None = None
    kinds: tuple[str, ...] = ()
    include_internal: bool = False
    since: int | None = None


@dataclass(frozen=True)
class HistoryQuery:
    account_id: str
    kinds: tuple[Kind, ...]
    include_internal: bool
    since: int | None
    fingerprint: str


@dataclass(frozen=True)
class Continuation:
    session_id: str
    fingerprint: str
    before_time: int
    activity_id: str


@dataclass(frozen=True)
class ListResponse:
    items: tuple[Activity, ...]
    next_token: str | None
    session_id: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "items": [item.to_dict() for item in self.items],
            "next_token": self.next_token,
            "session_id": self.session_id,
        }
