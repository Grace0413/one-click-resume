# Local Notifications

A synchronous Python service for delivering notifications to registered email
recipients. Everything runs in process: the local transport records deliveries
instead of connecting to an email provider. No network services are needed.

Requires Python 3.9 or newer and pytest. Run the test suite from this directory:

```sh
python -m pytest -q
```

If pytest is not installed, create a virtual environment and install the test
extras with `python -m pip install -e '.[test]'`.

## Usage

```python
from notify import MemoryStore, MemoryTransport, Message, NotificationService, Recipient

store = MemoryStore()
transport = MemoryTransport()
store.add_recipient(Recipient("user-1", "user@example.com"))
service = NotificationService(store, transport)
delivery = service.send("user-1", Message("Welcome", "Thanks for joining."))
assert service.history()[0] == delivery
```

Recipients can be disabled or have their address updated. Single sends raise
application errors on invalid input or transport failure. Batch sends preserve
input order and collect expected per-recipient failures. History includes only
successful sends, newest first. Stored records are immutable.

The transport supports deterministic failure simulation. The service accepts
clock and ID factories so callers can make tests deterministic. Storage is
in-memory and is discarded when the process ends. Concurrent callers and durable
persistence are outside this application's current scope.
