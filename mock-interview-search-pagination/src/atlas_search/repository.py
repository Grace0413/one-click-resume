"""Storage contracts and thread-safe in-memory adapters."""

from threading import RLock
from typing import Iterable, Protocol

from .errors import MissingDocument, UnknownUser
from .models import Document, User


class DocumentRepository(Protocol):
    @property
    def revision(self) -> int: ...

    def list_workspace(self, workspace: str) -> tuple[Document, ...]: ...

    def get(self, document_id: str) -> Document | None: ...


class UserRepository(Protocol):
    def get(self, user_id: str) -> User: ...


class InMemoryDocumentRepository:
    """Atomic record replacement; readers never receive mutable storage state."""

    def __init__(self, documents: Iterable[Document] = ()) -> None:
        self._lock = RLock()
        self._documents: dict[str, Document] = {}
        self._revision = 0
        for document in documents:
            self.upsert(document)

    @property
    def revision(self) -> int:
        with self._lock:
            return self._revision

    def list_workspace(self, workspace: str) -> tuple[Document, ...]:
        with self._lock:
            return tuple(document for document in self._documents.values()
                         if document.workspace == workspace)

    def get(self, document_id: str) -> Document | None:
        with self._lock:
            return self._documents.get(document_id)

    def upsert(self, document: Document) -> None:
        with self._lock:
            self._documents[document.id] = document
            self._revision += 1

    def delete(self, document_id: str) -> None:
        with self._lock:
            if document_id not in self._documents:
                raise MissingDocument(document_id)
            del self._documents[document_id]
            self._revision += 1


class InMemoryUserRepository:
    def __init__(self, users: Iterable[User] = ()) -> None:
        self._lock = RLock()
        self._users = {user.id: user for user in users}

    def get(self, user_id: str) -> User:
        with self._lock:
            try:
                return self._users[user_id]
            except KeyError as error:
                raise UnknownUser(f"unknown user: {user_id}") from error

    def upsert(self, user: User) -> None:
        with self._lock:
            self._users[user.id] = user
