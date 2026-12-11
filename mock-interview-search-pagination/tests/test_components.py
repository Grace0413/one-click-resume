from dataclasses import replace

import pytest

from atlas_search.config import SearchConfig
from atlas_search.cursor import CursorCodec
from atlas_search.errors import InvalidCursor, InvalidRequest, MissingDocument
from atlas_search.models import CursorState, Document, SearchRequest, User, Visibility
from atlas_search.policy import WorkspaceAccessPolicy
from atlas_search.query import make_query, snippet, tokenize
from atlas_search.ranking import TextRanker
from atlas_search.repository import InMemoryDocumentRepository


def query(text='handbook', **kwargs):
    return make_query(SearchRequest('u', 'w', text, **kwargs), SearchConfig())


def test_query_canonicalization():
    left = query('  Handbook POLICY handbook ', tags=(' Company ', 'company'))
    right = query('policy handbook', tags=('company',))
    assert left.fingerprint == right.fingerprint
    assert left.terms == ('handbook', 'policy')
    assert left.tags == ('company',)


def test_unicode_tokenization():
    assert tokenize('ＣＡＦÉ, Café_guide!') == ('café', 'café', 'guide')


@pytest.mark.parametrize('text', ['', '   ', '!!!', 'x' * 201])
def test_invalid_query(text):
    with pytest.raises(InvalidRequest):
        query(text)


def test_snippet_short_body():
    assert snippet('  Some\n handbook   content ', ('handbook',)) == 'Some handbook content'


def test_snippet_long_body():
    excerpt = snippet('intro ' * 40 + 'handbook ' + 'details ' * 40, ('handbook',))
    assert 'handbook' in excerpt
    assert excerpt.startswith('…') and excerpt.endswith('…')
    assert len(excerpt) <= 142


def test_ranking_requires_all_terms():
    documents = (
        Document('a', 'w', 'Handbook', 'Payroll policy'),
        Document('b', 'w', 'Handbook', 'Travel information'),
    )
    assert [c.document_id for c in TextRanker(SearchConfig()).rank(
        documents, query('handbook policy'))] == ['a']


def test_rank_ties_are_stable():
    documents = tuple(Document(i, 'w', 'Handbook', 'content') for i in ('c', 'a', 'b'))
    ranked = TextRanker(SearchConfig()).rank(documents, query())
    assert [c.document_id for c in ranked] == ['a', 'b', 'c']


def test_title_matches_outweigh_body_matches():
    documents = (Document('body', 'w', 'Guide', 'handbook'),
                 Document('title', 'w', 'Handbook', 'guide'))
    ranked = TextRanker(SearchConfig()).rank(documents, query())
    assert ranked[0].document_id == 'title'


def test_term_frequency_is_bounded():
    ranker = TextRanker(SearchConfig())
    a = Document('a', 'w', 'Guide', 'handbook ' * 5)
    b = Document('b', 'w', 'Guide', 'handbook ' * 100)
    ranked = ranker.rank((a, b), query())
    assert ranked[0].score == ranked[1].score


@pytest.mark.parametrize('visibility,groups,member,allowed', [
    (Visibility.PUBLIC, frozenset(), False, True),
    (Visibility.MEMBERS, frozenset(), False, False),
    (Visibility.MEMBERS, frozenset(), True, True),
    (Visibility.GROUP, frozenset({'eng'}), True, True),
    (Visibility.GROUP, frozenset({'ops'}), True, False),
    (Visibility.GROUP, frozenset({'eng'}), False, False),
])
def test_access_policy(visibility, groups, member, allowed):
    user = User('u', frozenset({'w'}) if member else frozenset(), frozenset({'eng'}))
    document = Document('a', 'w', 'Handbook', 'content', visibility=visibility, groups=groups)
    assert WorkspaceAccessPolicy().can_read(user, document) is allowed


def test_unpublished_public_document_is_not_readable():
    document = Document('a', 'w', 'Handbook', '', visibility=Visibility.PUBLIC,
                        published=False)
    assert not WorkspaceAccessPolicy().can_read(User('u', frozenset()), document)


def test_repository_replaces_immutable_records():
    original = Document('a', 'w', 'Handbook', '')
    store = InMemoryDocumentRepository([original])
    revision = store.revision
    store.upsert(replace(original, title='Updated'))
    assert original.title == 'Handbook'
    assert store.get('a').title == 'Updated'
    assert store.revision == revision + 1
    store.delete('a')
    assert store.get('a') is None
    with pytest.raises(MissingDocument):
        store.delete('a')


def test_repository_workspace_isolation():
    store = InMemoryDocumentRepository([Document('a', 'w', 'A', ''),
                                        Document('b', 'other', 'B', '')])
    assert [document.id for document in store.list_workspace('w')] == ['a']


def test_cursor_roundtrip():
    codec = CursorCodec('secret')
    state = CursorState('snapshot', 'fingerprint', 'user', 17)
    assert codec.decode(codec.encode(state)) == state


@pytest.mark.parametrize('token', ['', 'abc', 'a.b.c', '!!!.???', 'a' * 4097])
def test_malformed_cursor(token):
    with pytest.raises(InvalidCursor):
        CursorCodec('secret').decode(token)


def test_cursor_signature():
    token = CursorCodec('one').encode(CursorState('s', 'q', 'u', 0))
    with pytest.raises(InvalidCursor):
        CursorCodec('two').decode(token)


@pytest.mark.parametrize('settings', [
    {'default_page_size': 0}, {'max_page_size': 5}, {'cache_capacity': 0},
    {'snapshot_ttl_seconds': 0}, {'title_weight': -1}, {'cursor_secret': ''},
])
def test_invalid_configuration(settings):
    with pytest.raises(ValueError):
        SearchConfig(**settings)
