"""Application composition and local demo fixtures."""

from dataclasses import dataclass
from typing import Iterable

from .cache import SnapshotCache
from .clock import Clock, SystemClock
from .config import SearchConfig
from .cursor import CursorCodec
from .models import Document, User, Visibility
from .policy import WorkspaceAccessPolicy
from .ranking import TextRanker
from .repository import InMemoryDocumentRepository, InMemoryUserRepository
from .service import ResultReader, SearchService


@dataclass(frozen=True)
class Application:
    service: SearchService
    documents: InMemoryDocumentRepository
    users: InMemoryUserRepository
    cache: SnapshotCache


def build_application(documents: Iterable[Document] = (), users: Iterable[User] = (),
                      config: SearchConfig | None = None,
                      clock: Clock | None = None) -> Application:
    settings = config or SearchConfig()
    document_store = InMemoryDocumentRepository(documents)
    user_store = InMemoryUserRepository(users)
    cache = SnapshotCache(clock or SystemClock(), settings.snapshot_ttl_seconds,
                          settings.cache_capacity)
    policy = WorkspaceAccessPolicy()
    reader = ResultReader(document_store, policy)
    service = SearchService(document_store, user_store, TextRanker(settings), cache,
                            CursorCodec(settings.cursor_secret), reader, settings)
    return Application(service, document_store, user_store, cache)


def demo_application(config: SearchConfig | None = None) -> Application:
    records = [
        ("a01", "Engineering handbook", Visibility.GROUP, {"engineering"}, 100),
        ("a02", "Employee handbook", Visibility.MEMBERS, set(), 90),
        ("a03", "Benefits handbook", Visibility.MEMBERS, set(), 80),
        ("a04", "Operations handbook", Visibility.GROUP, {"operations"}, 70),
        ("a05", "Travel handbook", Visibility.MEMBERS, set(), 60),
        ("a06", "Security handbook", Visibility.MEMBERS, set(), 50),
        ("a07", "Leadership handbook", Visibility.GROUP, {"leadership"}, 40),
        ("a08", "Remote work handbook", Visibility.MEMBERS, set(), 30),
    ]
    documents = [Document(
        id=identifier, workspace="acme", title=title,
        body=f"The {title.lower()} explains current policies and contact information.",
        tags=("company", "policies"), visibility=visibility,
        groups=frozenset(groups), popularity=popularity,
    ) for identifier, title, visibility, groups, popularity in records]
    users = [
        User("alex", frozenset({"acme"})),
        User("sam", frozenset({"acme"}),
             frozenset({"engineering", "operations", "leadership"})),
        User("guest", frozenset()),
    ]
    return build_application(documents, users, config)
