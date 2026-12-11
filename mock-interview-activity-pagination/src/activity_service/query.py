"""Request validation and canonical filter identity."""

import hashlib
import json

from .config import Config
from .errors import InvalidRequest
from .models import HistoryQuery, Kind, ListRequest


def build_query(request: ListRequest) -> HistoryQuery:
    if not isinstance(request.account_id, str) or not request.account_id.strip():
        raise InvalidRequest("account is required")
    if not isinstance(request.include_internal, bool):
        raise InvalidRequest("include_internal must be boolean")
    if request.since is not None:
        if isinstance(request.since, bool) or not isinstance(request.since, int):
            raise InvalidRequest("since must be an integer timestamp")
        if request.since < 0:
            raise InvalidRequest("since cannot be negative")
    try:
        kinds = tuple(sorted({Kind(value) for value in request.kinds},
                             key=lambda kind: kind.value))
    except (ValueError, TypeError) as error:
        raise InvalidRequest("unknown activity kind") from error
    values = {
        "account": request.account_id,
        "kinds": [kind.value for kind in kinds],
        "internal": request.include_internal,
        "since": request.since,
    }
    raw = json.dumps(values, sort_keys=True, separators=(",", ":")).encode()
    return HistoryQuery(request.account_id, kinds, request.include_internal,
                        request.since, hashlib.sha256(raw).hexdigest())


def resolve_limit(request: ListRequest, config: Config) -> int:
    limit = config.default_limit if request.limit is None else request.limit
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise InvalidRequest("limit must be an integer")
    if not 1 <= limit <= config.max_limit:
        raise InvalidRequest(f"limit must be between 1 and {config.max_limit}")
    return limit
