"""Deterministic truthfulness gates for proposed resume bullets."""

from __future__ import annotations

import re

from .facts import FactDatabase
from .keywords import KeywordTaxonomy, normalize_many
from .models import (
    ReviewStatus,
    SupportStatus,
    TailoredBullet,
    ValidationIssue,
    ValidationResult,
)


def validate_bullet(
    bullet: TailoredBullet,
    database: FactDatabase,
    taxonomy: KeywordTaxonomy | None = None,
) -> ValidationResult:
    """Validate explicit bullet claims against approved source facts.

    This intentionally does not claim to prove semantic entailment. A later
    semantic reviewer can add issues, but it may never override these gates.
    """

    issues: list[ValidationIssue] = []
    facts = []

    if not bullet.source_fact_ids:
        issues.append(
            ValidationIssue(
                code="NO_PROVENANCE",
                message="A generated bullet must cite at least one source fact.",
                support_status=SupportStatus.UNSUPPORTED,
            )
        )

    for fact_id in bullet.source_fact_ids:
        fact = database.facts.get(fact_id)
        if fact is None:
            issues.append(
                ValidationIssue(
                    code="UNKNOWN_FACT",
                    message=f"Unknown source fact: {fact_id}",
                    support_status=SupportStatus.UNSUPPORTED,
                )
            )
            continue
        facts.append(fact)
        if fact.experience_id != bullet.experience_id:
            issues.append(
                ValidationIssue(
                    code="CROSS_EXPERIENCE_FACT",
                    message=f"Fact {fact_id} belongs to another experience.",
                    support_status=SupportStatus.UNSUPPORTED,
                )
            )
        if fact.review_status is not ReviewStatus.APPROVED:
            issues.append(
                ValidationIssue(
                    code="UNAPPROVED_FACT",
                    message=f"Fact {fact_id} has not been approved.",
                    support_status=SupportStatus.REVIEW_REQUIRED,
                )
            )

    supported_values = [
        technology for fact in facts for technology in fact.technologies
    ]
    if taxonomy is not None:
        supported_values.extend(
            term.canonical
            for fact in facts
            for term in taxonomy.find_terms(fact.statement)
        )
        supported_values.extend(
            term.canonical
            for fact in facts
            for metric_id in fact.metric_ids
            for term in taxonomy.find_terms(database.metrics[metric_id].description)
        )
    supported_technologies = (
        {value.casefold() for value in normalize_many(supported_values, taxonomy)}
        if taxonomy is not None
        else {value.casefold() for value in supported_values}
    )
    for technology in bullet.claimed_technologies:
        normalized = (
            taxonomy.normalize(technology) or technology
            if taxonomy is not None
            else technology
        )
        if normalized.casefold() not in supported_technologies:
            issues.append(
                ValidationIssue(
                    code="UNSUPPORTED_TECHNOLOGY",
                    message=f"Technology is not supported by cited facts: {technology}",
                    support_status=SupportStatus.UNSUPPORTED,
                )
            )

    supported_metrics = {metric_id for fact in facts for metric_id in fact.metric_ids}
    for metric_id in bullet.claimed_metric_ids:
        if metric_id not in supported_metrics:
            issues.append(
                ValidationIssue(
                    code="UNSUPPORTED_METRIC",
                    message=f"Metric is not supported by cited facts: {metric_id}",
                    support_status=SupportStatus.UNSUPPORTED,
                )
            )

    if taxonomy is not None and facts:
        allowed_terms = set()
        for fact in facts:
            allowed_terms.update(normalize_many(fact.technologies, taxonomy))
            allowed_terms.update(
                term.canonical for term in taxonomy.find_terms(fact.statement)
            )
            for metric_id in fact.metric_ids:
                allowed_terms.update(
                    term.canonical
                    for term in taxonomy.find_terms(
                        database.metrics[metric_id].description
                    )
                )
        detected_terms = {
            term.canonical for term in taxonomy.find_terms(bullet.text)
        }
        for term in sorted(detected_terms - allowed_terms):
            issues.append(
                ValidationIssue(
                    code="UNSUPPORTED_TEXT_KEYWORD",
                    message=f"Bullet text introduces a term unsupported by cited facts: {term}",
                    support_status=SupportStatus.UNSUPPORTED,
                )
            )

        declared = set(normalize_many(bullet.claimed_technologies, taxonomy))
        for term in sorted(detected_terms - declared):
            issues.append(
                ValidationIssue(
                    code="UNDECLARED_TEXT_KEYWORD",
                    message=f"Bullet text uses a taxonomy term not declared by the LLM: {term}",
                    support_status=SupportStatus.REVIEW_REQUIRED,
                )
            )

    allowed_number_tokens = {
        token
        for fact in facts
        for metric_id in fact.metric_ids
        for token in _number_tokens(database.metrics[metric_id].value)
    }
    allowed_number_tokens.update(
        token for fact in facts for token in _number_tokens(fact.statement)
    )
    for token in sorted(_number_tokens(bullet.text) - allowed_number_tokens):
        issues.append(
            ValidationIssue(
                code="UNSUPPORTED_NUMBER",
                message=f"Bullet text contains an unsupported number: {token}",
                support_status=SupportStatus.UNSUPPORTED,
            )
        )

    return ValidationResult(issues=tuple(issues))


def _number_tokens(text: str) -> set[str]:
    return set(
        re.findall(
            r"(?<!\w)(?:[>$~]?\$?\d+(?:[.,]\d+)*(?:\s*[–-]\s*\d+(?:[.,]\d+)*)?%?\+?)",
            text,
        )
    )
