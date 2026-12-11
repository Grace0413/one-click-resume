"""Text candidate selection and deterministic scoring."""

from collections import Counter
from typing import Protocol

from .config import SearchConfig
from .models import Document, QuerySpec, RankedCandidate
from .query import normalize, tokenize


class Ranker(Protocol):
    def rank(self, documents: tuple[Document, ...],
             query: QuerySpec) -> tuple[RankedCandidate, ...]: ...


class TextRanker:
    def __init__(self, config: SearchConfig) -> None:
        self._config = config

    def rank(self, documents: tuple[Document, ...],
             query: QuerySpec) -> tuple[RankedCandidate, ...]:
        candidates: list[RankedCandidate] = []
        for document in documents:
            if normalize(document.locale) != query.locale:
                continue
            normalized_tags = {normalize(tag) for tag in document.tags}
            if not set(query.tags).issubset(normalized_tags):
                continue
            title = Counter(tokenize(document.title))
            body = Counter(tokenize(document.body))
            tag_words = Counter(word for tag in document.tags for word in tokenize(tag))
            if not all(term in title or term in body or term in tag_words
                       for term in query.terms):
                continue
            score = sum(
                self._config.title_weight * min(title[term], 3)
                + self._config.body_weight * min(body[term], 5)
                + self._config.tag_weight * min(tag_words[term], 2)
                for term in query.terms
            )
            score += document.popularity * self._config.popularity_weight
            candidates.append(RankedCandidate(document.id, score))
        return tuple(sorted(candidates, key=lambda item: (-item.score, item.document_id)))
