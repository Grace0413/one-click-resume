"""Controlled keyword taxonomy and deterministic normalization."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", " ", value.casefold()).strip()


@dataclass(frozen=True)
class TaxonomyTerm:
    canonical: str
    category: str
    aliases: tuple[str, ...] = ()

    @property
    def forms(self) -> tuple[str, ...]:
        return (self.canonical, *self.aliases)


@dataclass(frozen=True)
class KeywordTaxonomy:
    terms: tuple[TaxonomyTerm, ...]
    category_weights: dict[str, float]
    priority_weights: dict[str, int]

    @classmethod
    def load(cls, path: str | Path) -> KeywordTaxonomy:
        with Path(path).open(encoding="utf-8") as stream:
            document = yaml.safe_load(stream)
        return cls.from_mapping(document)

    @classmethod
    def from_mapping(cls, document: dict[str, Any]) -> KeywordTaxonomy:
        global_aliases = {
            _key(alias): canonical
            for alias, canonical in document.get("aliases", {}).items()
        }
        terms = []
        for item in document.get("terms", []):
            canonical = item["canonical"]
            aliases = list(item.get("aliases", []))
            aliases.extend(
                alias
                for alias, target in global_aliases.items()
                if _key(target) == _key(canonical)
            )
            terms.append(
                TaxonomyTerm(
                    canonical=canonical,
                    category=item["category"],
                    aliases=tuple(dict.fromkeys(aliases)),
                )
            )
        return cls(
            terms=tuple(terms),
            category_weights={
                name: float(config["weight"])
                for name, config in document.get("categories", {}).items()
            },
            priority_weights={
                name: int(weight)
                for name, weight in document.get("priority_weights", {}).items()
            },
        )

    def normalize(self, value: str) -> str | None:
        candidate = _key(value)
        for term in self.terms:
            if candidate in {_key(form) for form in term.forms}:
                return term.canonical
        return None

    def find_terms(self, text: str) -> dict[TaxonomyTerm, tuple[str, ...]]:
        found: dict[TaxonomyTerm, tuple[str, ...]] = {}
        for term in self.terms:
            evidence = tuple(
                form for form in term.forms if _contains_form(text, form)
            )
            if evidence:
                found[term] = evidence
        canonical = {term.canonical: term for term in found}
        # Avoid treating the statistical concept "causal inference" as a claim
        # about model-serving inference merely because the words overlap.
        if "causal inference" in canonical and "inference" in canonical:
            found.pop(canonical["inference"])
        return found


def _contains_form(text: str, form: str) -> bool:
    pattern = rf"(?<![\w+#]){re.escape(form)}(?![\w+#])"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def normalize_many(
    values: Iterable[str], taxonomy: KeywordTaxonomy
) -> set[str]:
    normalized = set()
    for value in values:
        normalized.add(taxonomy.normalize(value) or value.strip())
    return normalized
