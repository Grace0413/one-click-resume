"""Deterministic baseline job-description analysis."""

from __future__ import annotations

import re

from .keywords import KeywordTaxonomy
from .models import JDAnalysis, Keyword, Priority, RoleMetadata


_P0_MARKERS = (
    "required",
    "requirements",
    "must have",
    "minimum qualifications",
    "basic qualifications",
)
_P1_MARKERS = (
    "preferred",
    "nice to have",
    "bonus",
    "desired",
)
_RESPONSIBILITY_MARKERS = (
    "responsibilities",
    "what you'll do",
    "what you will do",
    "the role",
)


def analyze_jd(text: str, taxonomy: KeywordTaxonomy) -> JDAnalysis:
    sections = _split_sections(text)
    found = taxonomy.find_terms(text)
    any_of_groups = _any_of_groups(text, taxonomy)
    keywords = []
    for term, evidence in found.items():
        occurrences = sum(_count_form(text, form) for form in term.forms)
        priority = _priority_for_term(term.forms, sections, occurrences)
        keywords.append(
            Keyword(
                canonical=term.canonical,
                category=term.category,
                priority=priority,
                evidence=evidence,
                requirement_group=any_of_groups.get(term.canonical),
            )
        )
    keywords.sort(key=lambda item: (item.priority.value, item.category, item.canonical))
    return JDAnalysis(
        metadata=_extract_metadata(text),
        keywords=tuple(keywords),
        responsibility_sentences=_responsibility_sentences(text),
    )


def _priority_for_term(
    forms: tuple[str, ...], sections: dict[str, str], occurrences: int
) -> Priority:
    if any(_contains_any(sections.get("required", ""), form) for form in forms):
        return Priority.P0
    if any(_contains_any(sections.get("preferred", ""), form) for form in forms):
        return Priority.P1
    if occurrences >= 2:
        return Priority.P1
    return Priority.P2


def _split_sections(text: str) -> dict[str, str]:
    buckets: dict[str, list[str]] = {"other": []}
    active = "other"
    for line in text.splitlines():
        normalized = line.casefold().strip().rstrip(":")
        if any(marker in normalized for marker in _P0_MARKERS):
            active = "required"
            buckets.setdefault(active, [])
        elif any(marker in normalized for marker in _P1_MARKERS):
            active = "preferred"
            buckets.setdefault(active, [])
        elif any(marker in normalized for marker in _RESPONSIBILITY_MARKERS):
            active = "responsibilities"
            buckets.setdefault(active, [])
        buckets.setdefault(active, []).append(line)
    return {name: "\n".join(lines) for name, lines in buckets.items()}


def _extract_metadata(text: str) -> RoleMetadata:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    fields: dict[str, str] = {}
    labels = {"company", "title", "location"}
    for line in lines:
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        if label.casefold().strip() in labels and value.strip():
            fields[label.casefold().strip()] = value.strip()

    experience = _first_match(
        r"\b(?:minimum of\s+)?\d+(?:\s*[-–]\s*\d+)?\+?\s+years?(?:\s+of)?\s+experience\b",
        text,
    )
    education = _first_match(
        r"\b(?:bachelor(?:'s)?|master(?:'s)?|ph\.?d\.?).{0,80}", text
    )
    return RoleMetadata(
        company=fields.get("company"),
        title=fields.get("title"),
        location=fields.get("location"),
        experience_requirement=experience,
        education_requirement=education,
    )


def _responsibility_sentences(text: str) -> tuple[str, ...]:
    sections = _split_sections(text)
    section = sections.get("responsibilities", "")
    results = []
    for line in section.splitlines()[1:]:
        cleaned = re.sub(r"^\s*[-*•]\s*", "", line).strip()
        if cleaned:
            results.append(cleaned)
    return tuple(results)


def _count_form(text: str, form: str) -> int:
    pattern = rf"(?<![\w+#]){re.escape(form)}(?![\w+#])"
    return len(re.findall(pattern, text, flags=re.IGNORECASE))


def _contains_any(text: str, form: str) -> bool:
    return _count_form(text, form) > 0


def _first_match(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE)
    return match.group(0).strip() if match else None


def _any_of_groups(text: str, taxonomy: KeywordTaxonomy) -> dict[str, str]:
    groups: dict[str, str] = {}
    group_number = 0
    for line in text.splitlines():
        normalized = line.casefold()
        if "one of" not in normalized and "any of" not in normalized:
            continue
        terms = tuple(taxonomy.find_terms(line))
        if len(terms) < 2:
            continue
        group_number += 1
        group_id = f"any_of_{group_number}"
        for term in terms:
            groups[term.canonical] = group_id
    return groups
