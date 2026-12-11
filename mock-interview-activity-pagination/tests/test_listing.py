from dataclasses import replace
import pytest

from activity_service.bootstrap import build_application
from activity_service.config import Config
from activity_service.errors import InvalidRequest, InvalidToken, SessionExpired, UnknownAccount
from activity_service.models import Account, CustomerMessage, ListRequest


def ids(page):
    return [item.id for item in page.items]


def collect(service, request):
    result = []
    for _ in range(30):
        page = service.list_activity(request)
        result.extend(ids(page))
        if page.next_token is None:
            return result
        request = replace(request, token=page.next_token)
    pytest.fail('listing did not finish within 30 requests')


def test_export_history(app):
    page = app.service.list_activity(ListRequest('north', limit=30))
    assert ids(page) == ['message:101', 'ticket:101', 'message:102', 'ticket:102',
                         'ticket:103', 'message:103', 'ticket:104', 'message:104']
    assert page.next_token is None


def test_north_paged_history_matches_export(app):
    expected = ids(app.service.list_activity(ListRequest('north', limit=30)))
    actual = collect(app.service, ListRequest('north', limit=3))
    assert actual == expected


def test_north_second_page(app):
    full = app.service.list_activity(ListRequest('north', limit=30))
    print("full result:", [
        (item.id, item.occurred_at)
                for item in full.items
    ])
    first = app.service.list_activity(ListRequest('north', limit=3))
    print("first page:", [
        (item.id, item.occurred_at)
        for item in first.items
    ])
    second = app.service.list_activity(ListRequest('north', limit=3, token=first.next_token))
    print("second page:", [
            (item.id, item.occurred_at)
            for item in second.items
        ])
    assert ids(second) == ['ticket:102', 'ticket:103', 'message:103']


def test_south_paged_history(app):
    assert collect(app.service, ListRequest('south', limit=1)) == [
        'ticket:201', 'message:201', 'ticket:202']


def test_page_size_can_change(app):
    first = app.service.list_activity(ListRequest('south', limit=1))
    second = app.service.list_activity(ListRequest('south', limit=2, token=first.next_token))
    assert len(second.items) == 2
    assert second.next_token is None
    assert second.session_id == first.session_id


def test_kind_filter(app):
    page = app.service.list_activity(ListRequest('north', kinds=('message',)))
    assert ids(page) == ['message:101', 'message:102', 'message:103', 'message:104']


def test_internal_filter(app):
    page = app.service.list_activity(ListRequest('north', include_internal=True))
    assert 'ticket:105' in ids(page)
    assert len(page.items) == 9


def test_since_filter(app):
    page = app.service.list_activity(ListRequest('north', since=900))
    assert ids(page) == ['message:101', 'ticket:101']


def test_no_matching_history(app):
    page = app.service.list_activity(ListRequest('north', since=2000))
    assert page.items == ()
    assert page.next_token is None


@pytest.mark.parametrize('changes', [
    {'account_id': 'south'}, {'kinds': ('message',)},
    {'include_internal': True}, {'since': 0},
])
def test_token_bound_to_filters(app, changes):
    first = app.service.list_activity(ListRequest('north', limit=1))
    request = replace(ListRequest('north', limit=1, token=first.next_token), **changes)
    with pytest.raises(InvalidToken):
        app.service.list_activity(request)


def test_equivalent_filters_accept_token(app):
    first = app.service.list_activity(ListRequest('south', limit=1,
                                                  kinds=('message', 'ticket')))
    second = app.service.list_activity(ListRequest('south', limit=1, token=first.next_token,
                                                   kinds=('ticket', 'message', 'ticket')))
    assert ids(second) == ['message:201']


def test_existing_session_ignores_new_records(app):
    first = app.service.list_activity(ListRequest('south', limit=1))
    app.messages.put(CustomerMessage('new', 'south', 900, 1000, 'Chris', 'Another question'))
    rest = app.service.list_activity(ListRequest('south', limit=30, token=first.next_token))
    assert 'message:new' not in ids(rest)
    assert 'message:new' in ids(app.service.list_activity(ListRequest('south', limit=30)))


def test_session_keeps_records_removed_from_storage(app):
    first = app.service.list_activity(ListRequest('south', limit=1))
    app.messages.remove('201')
    second = app.service.list_activity(ListRequest('south', limit=30, token=first.next_token))
    assert 'message:201' in ids(second)


def test_expiration(clock):
    messages = [CustomerMessage(str(i), 'a', i, i, 'User', 'Text') for i in range(3)]
    app = build_application([Account('a', 'A')], messages=messages,
                            config=Config(session_ttl=10), clock=clock)
    first = app.service.list_activity(ListRequest('a', limit=1))
    clock.advance(10)
    with pytest.raises(SessionExpired):
        app.service.list_activity(ListRequest('a', token=first.next_token))
    assert len(app.service.list_activity(ListRequest('a')).items) == 3


def test_inactive_account():
    app = build_application([Account('a', 'A', active=False)])
    with pytest.raises(InvalidRequest):
        app.service.list_activity(ListRequest('a'))


def test_unknown_account(app):
    with pytest.raises(UnknownAccount):
        app.service.list_activity(ListRequest('missing'))


@pytest.mark.parametrize('limit', [0, -1, 101, True, 2.5])
def test_invalid_limit(app, limit):
    with pytest.raises(InvalidRequest):
        app.service.list_activity(ListRequest('north', limit=limit))


@pytest.mark.parametrize('changes', [
    {'kinds': ('unknown',)}, {'since': -1}, {'since': True},
    {'since': '100'}, {'include_internal': 1}, {'account_id': ''},
])
def test_invalid_filters(app, changes):
    with pytest.raises(InvalidRequest):
        app.service.list_activity(replace(ListRequest('north'), **changes))


def test_response_serialization(app):
    payload = app.service.list_activity(ListRequest('south', limit=1)).to_dict()
    assert payload['items'][0]['kind'] == 'ticket'
    assert payload['items'][0]['id'] == 'ticket:201'
    assert isinstance(payload['next_token'], str)
