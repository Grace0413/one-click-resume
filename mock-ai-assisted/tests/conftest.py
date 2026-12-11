from datetime import datetime, timezone
from itertools import count

import pytest

from notify import MemoryStore, MemoryTransport, Message, NotificationService, Recipient


@pytest.fixture
def store():
    result = MemoryStore()
    result.add_recipient(Recipient('alice', 'alice@example.com'))
    result.add_recipient(Recipient('bob', 'bob@example.com'))
    result.add_recipient(Recipient('disabled', 'disabled@example.com', False))
    return result


@pytest.fixture
def transport():
    return MemoryTransport()


@pytest.fixture
def message():
    return Message('Account update', 'Your settings have changed.')


@pytest.fixture
def service(store, transport):
    sequence = count(1)
    return NotificationService(
        store, transport,
        clock=lambda: datetime(2026, 1, 1, tzinfo=timezone.utc),
        id_factory=lambda: f'delivery-{next(sequence)}',
    )
