"""Canonical query construction and display utilities."""

import hashlib
import json
import re
import unicodedata

from .config import SearchConfig
from .errors import InvalidRequest
from .models import QuerySpec, SearchRequest

_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_SPACE = re.compile(r"\s+")


def normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def tokenize(value: str) -> tuple[str, ...]:
    return tuple(_WORD.findall(normalize(value)))


def make_query(request: SearchRequest, config: SearchConfig) -> QuerySpec:
    if not request.workspace.strip() or not request.user_id.strip():
        raise InvalidRequest("user and workspace are required")
    if len(request.query) > config.max_query_length:
        raise InvalidRequest("query exceeds the configured length limit")
    terms = tuple(sorted(set(tokenize(request.query))))
    if not terms:
        raise InvalidRequest("query must contain at least one word")
    tags = tuple(sorted({normalize(tag) for tag in request.tags if normalize(tag)}))
    locale = normalize(request.locale)
    if not locale:
        raise InvalidRequest("locale is required")
    payload = {
        "workspace": request.workspace,
        "terms": terms,
        "tags": tags,
        "locale": locale,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    fingerprint = hashlib.sha256(encoded.encode()).hexdigest()
    return QuerySpec(request.workspace, terms, tags, locale, fingerprint)


def page_size(request: SearchRequest, config: SearchConfig) -> int:
    value = config.default_page_size if request.limit is None else request.limit
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidRequest("limit must be an integer")
    if not 1 <= value <= config.max_page_size:
        raise InvalidRequest(f"limit must be between 1 and {config.max_page_size}")
    return value


def snippet(body: str, terms: tuple[str, ...], width: int = 140) -> str:
    """Return a compact excerpt centered near the first matched term."""
    text = _SPACE.sub(" ", body).strip()
    if len(text) <= width:
        return text
    folded = normalize(text)
    positions = [folded.find(term) for term in terms if term in folded]
    start = max(0, min(positions, default=0) - width // 3)
    if start:
        boundary = text.find(" ", start)
        if boundary != -1 and boundary < start + 20:
            start = boundary + 1
    excerpt = text[start:start + width].rstrip()
    return ("…" if start else "") + excerpt + ("…" if start + width < len(text) else "")
