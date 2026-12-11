"""Storage contracts with in-memory implementations for local execution."""

from threading import RLock
from typing import Iterable, Protocol

from .errors import UnknownAccount
from .models import Account, CustomerMessage, TicketChange


class TicketRepository(Protocol):
    def for_account(self, account_id: str) -> tuple[TicketChange, ...]: ...


class MessageRepository(Protocol):
    def for_account(self, account_id: str) -> tuple[CustomerMessage, ...]: ...


class AccountRepository:
    def __init__(self, accounts: Iterable[Account]):
        self._accounts = {account.id: account for account in accounts}

    def get(self, account_id: str) -> Account:
        try:
            return self._accounts[account_id]
        except KeyError as error:
            raise UnknownAccount(f"unknown account: {account_id}") from error


class MemoryTicketRepository:
    def __init__(self, changes: Iterable[TicketChange] = ()):
        self._lock = RLock()
        self._changes = {change.id: change for change in changes}

    def for_account(self, account_id: str) -> tuple[TicketChange, ...]:
        with self._lock:
            return tuple(change for change in self._changes.values()
                         if change.account_id == account_id)

    def put(self, change: TicketChange) -> None:
        with self._lock:
            self._changes[change.id] = change

    def remove(self, change_id: str) -> None:
        with self._lock:
            del self._changes[change_id]


class MemoryMessageRepository:
    def __init__(self, messages: Iterable[CustomerMessage] = ()):
        self._lock = RLock()
        self._messages = {message.id: message for message in messages}

    def for_account(self, account_id: str) -> tuple[CustomerMessage, ...]:
        with self._lock:
            return tuple(message for message in self._messages.values()
                         if message.account_id == account_id)

    def put(self, message: CustomerMessage) -> None:
        with self._lock:
            self._messages[message.id] = message

    def remove(self, message_id: str) -> None:
        with self._lock:
            del self._messages[message_id]
