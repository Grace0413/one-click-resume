from dataclasses import FrozenInstanceError

import pytest

from notify import NotFoundError, Recipient, ValidationError


def test_registration_and_listing(store):
    assert [r.id for r in store.list_recipients()] == ['alice', 'bob', 'disabled']
    assert [r.id for r in store.list_recipients(True)] == ['alice', 'bob']


def test_duplicate_recipient_rejected(store):
    with pytest.raises(ValidationError):
        store.add_recipient(Recipient('alice', 'other@example.com'))
    assert store.get_recipient('alice').address == 'alice@example.com'


@pytest.mark.parametrize('address', ['bad', '@example.com', 'a@b', 'a@@example.com', ' a@example.com'])
def test_invalid_addresses(store, address):
    with pytest.raises(ValidationError):
        store.add_recipient(Recipient('new', address))


def test_enable_disable(store):
    original = store.get_recipient('alice')
    assert not store.set_enabled('alice', False).enabled
    assert original.enabled
    assert store.set_enabled('alice', True).enabled


def test_records_are_immutable(store):
    with pytest.raises(FrozenInstanceError):
        store.get_recipient('alice').address = 'other@example.com'


def test_unknown_delivery(store):
    with pytest.raises(NotFoundError):
        store.get_delivery('missing')


@pytest.mark.parametrize('limit', [0, -1, True, 1.5, '2'])
def test_invalid_history_limit(store, limit):
    with pytest.raises(ValidationError):
        store.list_deliveries(limit=limit)


def test_delivery_lookup(service, store, message):
    delivery = service.send('alice', message)
    assert store.get_delivery(delivery.id) == delivery
    assert store.delivery_count == 1
    with pytest.raises(ValidationError):
        store.save_delivery(delivery)
