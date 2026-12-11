import pytest

from activity_service.config import Config
from activity_service.errors import InvalidToken, SessionExpired
from activity_service.models import Continuation, CustomerMessage, ListRequest, TicketChange
from activity_service.query import build_query
from activity_service.repositories import MemoryMessageRepository, MemoryTicketRepository
from activity_service.sessions import SessionStore
from activity_service.sources import MessageSource, TicketSource, compact
from activity_service.tokens import TokenCodec


def test_token_roundtrip():
    codec = TokenCodec('secret')
    state = Continuation('session', 'query', 800, "id")
    assert codec.decode(codec.encode(state)) == state


def test_token_signature():
    token = TokenCodec('one').encode(Continuation('s', 'q', 0, "id"))
    with pytest.raises(InvalidToken):
        TokenCodec('two').decode(token)


@pytest.mark.parametrize('token', ['', 'abc', 'a.b.c', '!!!.???', 'a' * 4097])
def test_invalid_token(token):
    with pytest.raises(InvalidToken):
        TokenCodec('secret').decode(token)


def test_query_identity_excludes_page_size():
    assert build_query(ListRequest('a', limit=1)).fingerprint == build_query(
        ListRequest('a', limit=30)).fingerprint


def test_query_identity_normalizes_kind_order():
    first = build_query(ListRequest('a', kinds=('ticket', 'message', 'ticket')))
    second = build_query(ListRequest('a', kinds=('message', 'ticket')))
    assert first == second


def test_sources_preserve_occurrence_and_receipt_times():
    messages = MemoryMessageRepository([CustomerMessage('1', 'a', 10, 20, 'Pat', ' Hello\nthere ')])
    item = MessageSource(messages, 100).load('a')[0]
    assert item.occurred_at == 10
    assert item.received_at == 20
    assert item.summary == 'Hello there'


def test_source_ids_are_separate():
    tickets = MemoryTicketRepository([TicketChange('1', 'a', 10, 20, 'SUP-1', 'Lee', 'opened')])
    messages = MemoryMessageRepository([CustomerMessage('1', 'a', 10, 20, 'Pat', 'Hello')])
    assert TicketSource(tickets, 100).load('a')[0].id != MessageSource(messages, 100).load('a')[0].id


def test_repository_account_isolation():
    store = MemoryMessageRepository([CustomerMessage('1', 'a', 1, 1, 'Pat', 'A'),
                                     CustomerMessage('2', 'b', 2, 2, 'Chris', 'B')])
    assert [record.id for record in store.for_account('a')] == ['1']


def test_summary_compaction():
    assert compact(' a\n b  ', 20) == 'a b'
    assert compact('abcdefghijk', 5) == 'abcd…'


def test_session_deadline(clock):
    store = SessionStore(clock, ttl=10, capacity=2)
    session = store.create('q', ())
    clock.advance(9)
    assert store.get(session.id) is session
    clock.advance(1)
    with pytest.raises(SessionExpired):
        store.get(session.id)


def test_session_access_does_not_extend_expiry(clock):
    store = SessionStore(clock, ttl=10, capacity=2)
    session = store.create('q', ())
    clock.advance(9)
    store.get(session.id)
    clock.advance(2)
    assert store.size() == 0


def test_session_eviction(clock):
    store = SessionStore(clock, ttl=10, capacity=2)
    first = store.create('a', ())
    second = store.create('b', ())
    store.get(first.id)
    store.create('c', ())
    assert store.get(first.id) is first
    with pytest.raises(SessionExpired):
        store.get(second.id)


def test_session_clear(clock):
    store = SessionStore(clock, ttl=10, capacity=2)
    session = store.create('q', ())
    store.clear()
    with pytest.raises(SessionExpired):
        store.get(session.id)


@pytest.mark.parametrize('settings', [
    {'default_limit': 0}, {'max_limit': 5}, {'session_ttl': 0},
    {'session_capacity': 0}, {'token_secret': ''},
])
def test_invalid_config(settings):
    with pytest.raises(ValueError):
        Config(**settings)
