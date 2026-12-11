"""Immutable records passed across service components."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Visibility(str, Enum):
    PUBLIC = "public"
    MEMBERS = "members"
    GROUP = "group"


@dataclass(frozen=True)
class Document:
    id: str
    workspace: str
    title: str
    body: str
    tags: tuple[str, ...] = ()
    visibility: Visibility = Visibility.MEMBERS
    groups: frozenset[str] = field(default_factory=frozenset)
    published: bool = True
    popularity: int = 0
    locale: str = "en"

    def __post_init__(self) -> None:
        if not self.id or not self.workspace or not self.title.strip():
            raise ValueError("documents require an ID, workspace, and title")
        if self.popularity < 0:
            raise ValueError("popularity cannot be negative")
        if self.visibility == Visibility.GROUP and not self.groups:
            raise ValueError("group documents must name at least one group")


@dataclass(frozen=True)
class User:
    id: str
    workspaces: frozenset[str]
    groups: frozenset[str] = field(default_factory=frozenset)
    disabled: bool = False


@dataclass(frozen=True)
class SearchRequest:
    user_id: str
    workspace: str
    query: str
    limit: int | None = None
    cursor: str | None = None
    tags: tuple[str, ...] = ()
    locale: str = "en"


@dataclass(frozen=True)
class QuerySpec:
    workspace: str
    terms: tuple[str, ...]
    tags: tuple[str, ...]
    locale: str
    fingerprint: str


@dataclass(frozen=True)
class RankedCandidate:
    document_id: str
    score: float


@dataclass(frozen=True)
class SearchHit:
    id: str
    title: str
    snippet: str
    tags: tuple[str, ...]
    score: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "snippet": self.snippet,
            "tags": list(self.tags),
            "score": round(self.score, 4),
        }


@dataclass(frozen=True)
class SearchResponse:
    items: tuple[SearchHit, ...]
    next_cursor: str | None
    snapshot_id: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "items": [item.to_dict() for item in self.items],
            "next_cursor": self.next_cursor,
            "snapshot_id": self.snapshot_id,
        }


@dataclass(frozen=True)
class CursorState:
    snapshot_id: str
    fingerprint: str
    user_id: str
    offset: int
