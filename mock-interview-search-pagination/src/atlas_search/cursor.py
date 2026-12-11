"""Signed opaque continuation tokens."""

import base64
import binascii
import hashlib
import hmac
import json

from .errors import InvalidCursor
from .models import CursorState


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _decode(value: str) -> bytes:
    return base64.b64decode(value + "=" * (-len(value) % 4),
                            altchars=b"-_", validate=True)


class CursorCodec:
    VERSION = 1
    MAX_TOKEN_LENGTH = 4096

    def __init__(self, secret: str) -> None:
        self._secret = secret.encode("utf-8")

    def encode(self, state: CursorState) -> str:
        payload = {
            "v": self.VERSION,
            "snapshot": state.snapshot_id,
            "query": state.fingerprint,
            "user": state.user_id,
            "offset": state.offset,
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        signature = hmac.new(self._secret, raw, hashlib.sha256).digest()
        return _encode(raw) + "." + _encode(signature)

    def decode(self, token: str) -> CursorState:
        if not isinstance(token, str) or len(token) > self.MAX_TOKEN_LENGTH:
            raise InvalidCursor("invalid continuation token")
        try:
            payload_text, signature_text = token.split(".")
            raw = _decode(payload_text)
            signature = _decode(signature_text)
            expected = hmac.new(self._secret, raw, hashlib.sha256).digest()
            if not hmac.compare_digest(signature, expected):
                raise InvalidCursor("invalid continuation token")
            payload = json.loads(raw)
            if not isinstance(payload, dict) or payload.get("v") != self.VERSION:
                raise InvalidCursor("unsupported continuation token")
            strings = [payload[name] for name in ("snapshot", "query", "user")]
            if not all(isinstance(value, str) and value for value in strings):
                raise InvalidCursor("invalid continuation token")
            offset = payload["offset"]
            if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
                raise InvalidCursor("invalid continuation token")
            return CursorState(*strings, offset)
        except (ValueError, KeyError, TypeError, UnicodeError, binascii.Error) as error:
            raise InvalidCursor("invalid continuation token") from error
