"""Search orchestration and result presentation."""

from dataclasses import dataclass

from .cache import SearchSnapshot, SnapshotCache
from .config import SearchConfig
from .cursor import CursorCodec
from .errors import InvalidCursor
from .models import (CursorState, QuerySpec, SearchHit, SearchRequest,
                     SearchResponse, User)
from .policy import AccessPolicy
from .query import make_query, page_size, snippet
from .ranking import Ranker
from .repository import DocumentRepository, UserRepository


@dataclass(frozen=True)
class ResultWindow:
    items: tuple[SearchHit, ...]
    has_more: bool
    next_offset: int


class ResultReader:
    """Materialize ranked records against current storage and access policy."""

    def __init__(self, documents: DocumentRepository, policy: AccessPolicy) -> None:
        self._documents = documents
        self._policy = policy

    def read(self, snapshot: SearchSnapshot, user: User, query: QuerySpec,
             offset: int, limit: int) -> ResultWindow:
        items: list[SearchHit] = []
        has_more = False
        next_offset = offset
        for candidate in snapshot.candidates[offset:]:
            document = self._documents.get(candidate.document_id)
            if document is None or not self._policy.can_read(user, document):
                next_offset += 1
                continue
            if len(items) == limit:
                has_more = True
                break
            items.append(SearchHit(document.id, document.title,
                                   snippet(document.body, query.terms),
                                   document.tags, candidate.score))
        return ResultWindow(tuple(items), has_more, next_offset)


class SearchService:
    def __init__(self, documents: DocumentRepository, users: UserRepository,
                 ranker: Ranker, cache: SnapshotCache, codec: CursorCodec,
                 reader: ResultReader, config: SearchConfig) -> None:
        self._documents = documents
        self._users = users
        self._ranker = ranker
        self._cache = cache
        self._codec = codec
        self._reader = reader
        self._config = config

    def search(self, request: SearchRequest) -> SearchResponse:
        query = make_query(request, self._config)
        limit = page_size(request, self._config)
        user = self._users.get(request.user_id)
        snapshot, offset = self._resolve_snapshot(request, query)
        window = self._reader.read(snapshot, user, query, offset, limit)
        next_cursor = None
        if window.has_more:
            state = CursorState(snapshot.id, query.fingerprint, user.id,
                                window.next_offset + len(window.items))
            next_cursor = self._codec.encode(state)
        return SearchResponse(window.items, next_cursor, snapshot.id)

    def _resolve_snapshot(self, request: SearchRequest,
                          query: QuerySpec) -> tuple[SearchSnapshot, int]:
        if request.cursor is not None:
            state = self._codec.decode(request.cursor)
            if state.user_id != request.user_id or state.fingerprint != query.fingerprint:
                raise InvalidCursor("continuation token does not match this search")
            snapshot = self._cache.get(state.snapshot_id)
            if snapshot.fingerprint != query.fingerprint:
                raise InvalidCursor("continuation token does not match this snapshot")
            if state.offset > len(snapshot.candidates):
                raise InvalidCursor("continuation position is out of range")
            return snapshot, state.offset
        revision = self._documents.revision
        snapshot = self._cache.lookup(query.fingerprint, revision)
        if snapshot is None:
            documents = self._documents.list_workspace(query.workspace)
            candidates = self._ranker.rank(documents, query)
            snapshot = self._cache.store(query.fingerprint, revision, candidates)
        return snapshot, 0
