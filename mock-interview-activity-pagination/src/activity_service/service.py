"""Service boundary for account activity listing."""

from .config import Config
from .errors import InvalidRequest, InvalidToken
from .history import HistoryBuilder, HistoryReader
from .models import Continuation, HistoryQuery, ListRequest, ListResponse
from .query import build_query, resolve_limit
from .repositories import AccountRepository
from .sessions import HistorySession, SessionStore
from .tokens import TokenCodec


class ActivityService:
    def __init__(self, accounts: AccountRepository, builder: HistoryBuilder,
                 reader: HistoryReader, sessions: SessionStore,
                 codec: TokenCodec, config: Config):
        self._accounts = accounts
        self._builder = builder
        self._reader = reader
        self._sessions = sessions
        self._codec = codec
        self._config = config

    def list_activity(self, request: ListRequest) -> ListResponse:
        query = build_query(request)
        limit = resolve_limit(request, self._config)
        account = self._accounts.get(query.account_id)
        if not account.active:
            raise InvalidRequest("account is inactive")
        session, before_time, activity_id = self._resolve(request, query)
        page = self._reader.read(session.entries, before_time, limit, activity_id) # todo
        next_token = None
        if page.has_more:
            state = Continuation(session.id, query.fingerprint,
                                 page.items[-1].occurred_at, page.items[-1].id)
            next_token = self._codec.encode(state)
        return ListResponse(page.items, next_token, session.id)

    def _resolve(self, request: ListRequest,
                 query: HistoryQuery) -> tuple[HistorySession, int | None]:
        if request.token is None:
            entries = self._builder.build(query)
            return self._sessions.create(query.fingerprint, entries), None, None
        state = self._codec.decode(request.token) # todo
        if state.fingerprint != query.fingerprint:
            raise InvalidToken("token does not match the requested account and filters")
        session = self._sessions.get(state.session_id)
        if session.fingerprint != query.fingerprint:
            raise InvalidToken("token does not match the history session")
        return session, state.before_time, state.activity_id
