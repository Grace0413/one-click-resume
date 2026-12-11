"""Opaque signed history continuations."""

import base64
import hashlib
import hmac
import json

from .errors import InvalidToken
from .models import Continuation


def pack(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def unpack(text: str) -> bytes:
    return base64.b64decode(text + "=" * (-len(text) % 4), altchars=b"-_", validate=True)


class TokenCodec:
    VERSION = 1

    def __init__(self, secret: str):
        self._secret = secret.encode()

    def encode(self, state: Continuation) -> str:
        payload = {"v": self.VERSION, "session": state.session_id,
                   "query": state.fingerprint, "before": state.before_time, "activity_id": state.activity_id}
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        signature = hmac.new(self._secret, raw, hashlib.sha256).digest()
        return pack(raw) + "." + pack(signature)

    def decode(self, token: str) -> Continuation:
        if not isinstance(token, str) or len(token) > 4096:
            raise InvalidToken("invalid continuation token")
        try:
            body, signature = token.split(".")
            raw = unpack(body)
            expected = hmac.new(self._secret, raw, hashlib.sha256).digest()
            if not hmac.compare_digest(unpack(signature), expected):
                raise InvalidToken("invalid continuation token")
            payload = json.loads(raw)
            if not isinstance(payload, dict) or payload.get("v") != self.VERSION:
                raise InvalidToken("unsupported continuation token")
            session, query, before, activity_id = payload['session'], payload['query'], payload['before'], payload["activity_id"]
            if not all(isinstance(value, str) and value for value in (session, query)):
                raise InvalidToken("invalid continuation token")
            if isinstance(before, bool) or not isinstance(before, int) or before < 0:
                raise InvalidToken("invalid continuation position")
            return Continuation(session, query, before, activity_id)
        except (ValueError, TypeError, KeyError, UnicodeError) as error:
            raise InvalidToken("invalid continuation token") from error
