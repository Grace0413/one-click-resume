from dataclasses import replace

import pytest

from atlas_search.bootstrap import build_application
from atlas_search.config import SearchConfig
from atlas_search.errors import ExpiredCursor, InvalidCursor, InvalidRequest, UnknownUser
from atlas_search.models import Document, SearchRequest, User


def request(user='sam', **kwargs):
    return SearchRequest(user, 'acme', 'handbook', **kwargs)


def ids(page):
    return [item.id for item in page.items]


def collect(service, initial):
    result = []
    current = initial
    for _ in range(30):
        page = service.search(current)
        result.extend(ids(page))
        if page.next_cursor is None:
            return result
        current = replace(current, cursor=page.next_cursor)
    pytest.fail('search did not reach the end within 30 pages')


def test_complete_employee_search(app):
    page = app.service.search(request('alex', limit=20))
    assert ids(page) == ['a02', 'a03', 'a05', 'a06', 'a08']
    assert page.next_cursor is None


def test_all_access_user_can_follow_pages(app):
    assert collect(app.service, request(limit=3)) == [f'a{i:02}' for i in range(1, 9)]


def test_employee_can_follow_pages(app):
    expected = ids(app.service.search(request('alex', limit=20)))
    actual = collect(app.service, request('alex', limit=2))
    assert actual == expected


def test_second_employee_page(app):
    first = app.service.search(request('alex', limit=2))
    second = app.service.search(request('alex', limit=2, cursor=first.next_cursor))
    assert ids(first) == ['a02', 'a03']
    assert ids(second) == ['a05', 'a06']


def test_page_size_can_change(app):
    first = app.service.search(request(limit=1))
    second = app.service.search(request(limit=4, cursor=first.next_cursor))
    third = app.service.search(request(limit=20, cursor=second.next_cursor))
    assert ids(first) + ids(second) + ids(third) == [f'a{i:02}' for i in range(1, 9)]
    assert third.next_cursor is None


def test_search_snapshot_is_shared_without_sharing_permissions(app):
    sam = app.service.search(request(limit=20))
    alex = app.service.search(request('alex', limit=20))
    assert sam.snapshot_id == alex.snapshot_id
    assert len(sam.items) == 8
    assert len(alex.items) == 5
    assert app.cache.stats().hits == 1


def test_guest_has_no_results(app):
    page = app.service.search(request('guest', limit=2))
    assert page.items == ()
    assert page.next_cursor is None


def test_no_text_matches(app):
    page = app.service.search(replace(request(), query='unicorn'))
    assert page.items == ()
    assert page.next_cursor is None


def test_tag_filter(app):
    page = app.service.search(request(tags=('missing',)))
    assert page.items == ()
    matched = app.service.search(request(tags=('POLICIES',)))
    assert len(matched.items) == 8


def test_locale_filter(app):
    assert app.service.search(request(locale='fr')).items == ()


def test_equivalent_query_accepts_continuation(app):
    first = app.service.search(request(limit=2))
    following = replace(request(limit=2, cursor=first.next_cursor), query='  HANDBOOK  ')
    assert ids(app.service.search(following)) == ['a03', 'a04']


@pytest.mark.parametrize('changes', [
    {'user_id': 'alex'}, {'query': 'employee'}, {'workspace': 'other'},
    {'tags': ('company',)}, {'locale': 'fr'},
])
def test_cursor_bound_to_search(app, changes):
    first = app.service.search(request(limit=2))
    following = replace(request(limit=2, cursor=first.next_cursor), **changes)
    with pytest.raises(InvalidCursor):
        app.service.search(following)


def test_expired_snapshot_requires_restart(clock):
    documents = [Document(str(i), 'acme', 'Handbook', 'Company policies') for i in range(4)]
    app = build_application(documents, [User('sam', frozenset({'acme'}))],
                            SearchConfig(snapshot_ttl_seconds=10), clock)
    first = app.service.search(request(limit=1))
    clock.advance(10)
    with pytest.raises(ExpiredCursor):
        app.service.search(request(limit=1, cursor=first.next_cursor))
    assert app.service.search(request(limit=1)).snapshot_id != first.snapshot_id


def test_new_search_observes_repository_revision(app):
    first = app.service.search(request(limit=20))
    app.documents.upsert(Document('new', 'acme', 'Handbook', 'Handbook details',
                                  popularity=500))
    second = app.service.search(request(limit=20))
    assert second.snapshot_id != first.snapshot_id
    assert second.items[0].id == 'new'


def test_existing_snapshot_keeps_ranked_membership(app):
    first = app.service.search(request(limit=2))
    app.documents.upsert(Document('new', 'acme', 'Handbook', 'Handbook details',
                                  popularity=500))
    second = app.service.search(request(limit=20, cursor=first.next_cursor))
    assert second.snapshot_id == first.snapshot_id
    assert 'new' not in ids(second)


def test_disabled_user_cannot_read(app):
    user = app.users.get('sam')
    app.users.upsert(replace(user, disabled=True))
    assert app.service.search(request()).items == ()


@pytest.mark.parametrize('limit', [0, -1, 51, True, 2.5])
def test_invalid_limit(app, limit):
    with pytest.raises(InvalidRequest):
        app.service.search(request(limit=limit))


def test_unknown_user(app):
    with pytest.raises(UnknownUser):
        app.service.search(request('nobody'))


def test_default_page_size(app):
    assert len(app.service.search(request()).items) == 8


def test_response_serialization(app):
    page = app.service.search(request(limit=1))
    payload = page.to_dict()
    assert payload['items'][0]['id'] == 'a01'
    assert payload['items'][0]['tags'] == ['company', 'policies']
    assert payload['next_cursor'] == page.next_cursor
