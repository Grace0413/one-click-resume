import pytest

from notify import DeliveryError, Message, NotFoundError, ValidationError


def test_single_delivery(service, transport, message):
    result = service.send('alice', message)
    assert result.recipient_id == 'alice'
    assert result.address == 'alice@example.com'
    assert result.message == message
    assert result.provider_id == transport.sent[0].provider_id
    assert service.history() == (result,)


def test_repeated_calls_deliver_independently(service, transport, message):
    first = service.send('alice', message)
    second = service.send('alice', message)
    assert first.id != second.id
    assert transport.attempts == 2
    assert service.history() == (second, first)


def test_missing_recipient(service, transport, message):
    with pytest.raises(NotFoundError):
        service.send('unknown', message)
    assert transport.attempts == 0


def test_disabled_recipient(service, transport, message):
    with pytest.raises(ValidationError):
        service.send('disabled', message)
    assert transport.attempts == 0


def test_failure_is_not_recorded(service, transport, message):
    transport.fail_for('alice@example.com')
    with pytest.raises(DeliveryError):
        service.send('alice', message)
    assert service.history() == ()
    transport.recover('alice@example.com')
    assert service.send('alice', message).recipient_id == 'alice'
    assert transport.attempts == 2


def test_updated_address(service, store, message):
    first = service.send('alice', message)
    store.update_address('alice', 'new@example.com')
    second = service.send('alice', message)
    assert first.address == 'alice@example.com'
    assert second.address == 'new@example.com'


def test_batch_partial_failure(service, transport, message):
    transport.fail_for('bob@example.com')
    result = service.send_many(['alice', 'bob', 'unknown', 'alice'], message)
    assert result.success_count == 2
    assert result.failure_count == 2
    assert [item.recipient_id for item in result.items] == ['alice', 'bob', 'unknown', 'alice']
    assert [item.succeeded for item in result.items] == [True, False, False, True]
    assert all(item.error for item in result.items[1:3])
    assert transport.attempts == 3


def test_empty_batch(service, message):
    assert service.send_many([], message).items == ()


def test_batch_accepts_generator(service, message):
    result = service.send_many((x for x in ['alice', 'bob']), message)
    assert result.success_count == 2


def test_invalid_batch_content_rejects_before_sending(service, transport):
    with pytest.raises(ValidationError):
        service.send_many(['alice', 'bob'], Message('', 'content'))
    assert transport.attempts == 0


def test_unexpected_transport_error_propagates(service, monkeypatch, message):
    def broken(address, message):
        raise RuntimeError('transport implementation error')
    monkeypatch.setattr(service.transport, 'send', broken)
    with pytest.raises(RuntimeError):
        service.send_many(['alice'], message)


def test_history_filter_and_limit(service, message):
    first = service.send('alice', message)
    service.send('bob', message)
    latest = service.send('alice', message)
    assert service.history('alice') == (latest, first)
    assert service.history(limit=1) == (latest,)
    assert service.history('unknown') == ()


@pytest.mark.parametrize('message', [
    Message('', 'body'), Message('   ', 'body'), Message('subject', ''),
    Message('subject', ' '), Message('x' * 121, 'body'),
    Message('subject', 'x' * 10001), Message(None, 'body'), None,
])
def test_invalid_content(service, transport, message):
    with pytest.raises(ValidationError):
        service.send('alice', message)
    assert transport.attempts == 0


def test_content_preserves_whitespace(service):
    message = Message(' Subject ', ' Body\n')
    assert service.send('alice', message).message == message
