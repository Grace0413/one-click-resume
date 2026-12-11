"""Compose storage, source adapters, and the listing service."""

from dataclasses import dataclass
from typing import Iterable

from .config import Config
from .history import HistoryBuilder, HistoryReader
from .models import Account, CustomerMessage, TicketChange
from .repositories import AccountRepository, MemoryMessageRepository, MemoryTicketRepository
from .service import ActivityService
from .sessions import Clock, SessionStore, SystemClock
from .sources import MessageSource, TicketSource
from .tokens import TokenCodec


@dataclass(frozen=True)
class Application:
    service: ActivityService
    tickets: MemoryTicketRepository
    messages: MemoryMessageRepository
    sessions: SessionStore


def build_application(accounts: Iterable[Account],
                      tickets: Iterable[TicketChange] = (),
                      messages: Iterable[CustomerMessage] = (),
                      config: Config | None = None,
                      clock: Clock | None = None) -> Application:
    settings = config or Config()
    ticket_store = MemoryTicketRepository(tickets)
    message_store = MemoryMessageRepository(messages)
    sources = (TicketSource(ticket_store, settings.max_summary_length),
               MessageSource(message_store, settings.max_summary_length))
    sessions = SessionStore(clock or SystemClock(), settings.session_ttl,
                            settings.session_capacity)
    service = ActivityService(AccountRepository(accounts), HistoryBuilder(sources),
                              HistoryReader(), sessions, TokenCodec(settings.token_secret),
                              settings)
    return Application(service, ticket_store, message_store, sessions)


def demo_application(config: Config | None = None) -> Application:
    accounts = [Account("north", "Northwind"), Account("south", "Southridge")]
    tickets = [
        TicketChange("101", "north", 900, 910, "SUP-41", "Lee", "opened"),
        TicketChange("102", "north", 800, 850, "SUP-41", "Lee", "assigned"),
        TicketChange("103", "north", 800, 860, "SUP-42", "Morgan", "opened"),
        TicketChange("104", "north", 600, 610, "SUP-41", "Lee", "resolved"),
        TicketChange("105", "north", 500, 510, "SUP-43", "Morgan", "opened", True),
        TicketChange("201", "south", 950, 960, "SUP-51", "Lee", "opened"),
        TicketChange("202", "south", 750, 760, "SUP-51", "Lee", "resolved"),
    ]
    messages = [
        CustomerMessage("101", "north", 1000, 1010, "Pat", "Could you help with setup?"),
        CustomerMessage("102", "north", 800, 820, "Pat", "Here is the requested log."),
        CustomerMessage("103", "north", 700, 710, "Pat", "Thanks for investigating."),
        CustomerMessage("104", "north", 400, 430, "Pat", "Everything works now."),
        CustomerMessage("201", "south", 850, 870, "Chris", "Thank you for the update."),
    ]
    return build_application(accounts, tickets, messages, config)
