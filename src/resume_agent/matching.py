"""Explainable, deterministic ATS matching against approved facts."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace

from .facts import FactDatabase
from .keywords import KeywordTaxonomy, normalize_many
from .models import (
    ATSAnalysis,
    CategoryScore,
    GapStatus,
    JDAnalysis,
    KeywordAction,
    KeywordMatch,
    ReviewStatus,
)


def analyze_ats(
    jd: JDAnalysis,
    resume_keywords: Iterable[str],
    database: FactDatabase,
    taxonomy: KeywordTaxonomy,
    resume_text: str = "",
) -> ATSAnalysis:
    """Score visible resume keywords and classify gaps using approved facts."""

    visible = {value.casefold() for value in normalize_many(resume_keywords, taxonomy)}
    technology_support: dict[str, set[str]] = defaultdict(set)
    statement_support: dict[str, set[str]] = defaultdict(set)

    for fact in database.facts.values():
        if fact.review_status is not ReviewStatus.APPROVED:
            continue
        for technology in normalize_many(fact.technologies, taxonomy):
            technology_support[technology.casefold()].add(fact.id)
        for term in taxonomy.find_terms(fact.statement):
            statement_support[term.canonical.casefold()].add(fact.id)

    matches = []
    for keyword in jd.keywords:
        key = keyword.canonical.casefold()
        if key in visible:
            status = GapStatus.PRESENT
            fact_ids = technology_support[key] | statement_support[key]
        elif technology_support[key]:
            status = GapStatus.SUPPORTED_BUT_MISSING
            fact_ids = technology_support[key]
        elif statement_support[key]:
            status = GapStatus.SUPPORTED_BUT_WEAK
            fact_ids = statement_support[key]
        else:
            status = GapStatus.UNSUPPORTED
            fact_ids = set()
        action, assessment = _decision(status, keyword.priority.value)
        matches.append(
            KeywordMatch(
                keyword=keyword,
                status=status,
                action=action,
                assessment=assessment,
                matched_fact_ids=tuple(sorted(fact_ids)),
                resume_evidence=(
                    _resume_evidence(resume_text, keyword.canonical, taxonomy)
                    if status is GapStatus.PRESENT
                    else ()
                ),
            )
        )

    satisfied_groups = {
        match.keyword.requirement_group
        for match in matches
        if match.keyword.requirement_group
        and match.status is GapStatus.PRESENT
    }
    matches = [
        replace(
            match,
            assessment=(
                match.assessment
                + " This keyword belongs to an any-of requirement group that is already satisfied by another visible alternative."
            ),
        )
        if match.keyword.requirement_group in satisfied_groups
        and match.status is not GapStatus.PRESENT
        else match
        for match in matches
    ]

    score_units: dict[tuple[str, str], list[int]] = {}
    for match in matches:
        weight = taxonomy.priority_weights[match.keyword.priority.value]
        unit = (
            match.keyword.category,
            match.keyword.requirement_group or match.keyword.canonical,
        )
        earned, possible = score_units.get(unit, [0, 0])
        possible = max(possible, weight)
        if match.status is GapStatus.PRESENT:
            earned = max(earned, weight)
        score_units[unit] = [earned, possible]

    category_totals: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for (category, _), (earned, possible) in score_units.items():
        category_totals[category][0] += earned
        category_totals[category][1] += possible

    scores = tuple(
        CategoryScore(category, earned, possible)
        for category, (earned, possible) in sorted(category_totals.items())
    )
    active_weight = sum(
        taxonomy.category_weights.get(score.category, 0.0)
        for score in scores
        if score.possible_weight
    )
    overall = (
        sum(
            score.percentage * taxonomy.category_weights.get(score.category, 0.0)
            for score in scores
            if score.possible_weight
        )
        / active_weight
        if active_weight
        else 100.0
    )
    return ATSAnalysis(
        overall_score=round(overall, 1),
        category_scores=scores,
        matches=tuple(matches),
    )


def _decision(status: GapStatus, priority: str) -> tuple[KeywordAction, str]:
    if status is GapStatus.PRESENT:
        if priority in {"P0", "P1"}:
            return (
                KeywordAction.EMPHASIZE_EXISTING,
                "The keyword is already visible and important in the JD; preserve it and strengthen its most relevant factual context only when useful.",
            )
        return (
            KeywordAction.KEEP_AS_IS,
            "The keyword is already visible; no wording change is required.",
        )
    if status is GapStatus.SUPPORTED_BUT_MISSING:
        return (
            KeywordAction.ADD_SUPPORTED,
            "Approved facts support the keyword, but the current resume does not state it visibly; a minimal factual wording edit is allowed.",
        )
    if status is GapStatus.SUPPORTED_BUT_WEAK:
        return (
            KeywordAction.STRENGTHEN_SUPPORTED,
            "The concept is supported indirectly by approved facts; strengthen wording conservatively without broadening the claim.",
        )
    return (
        KeywordAction.DO_NOT_ADD,
        "Neither the current resume nor approved experience facts support this keyword; report it but never insert it.",
    )


def _resume_evidence(
    resume_text: str, canonical: str, taxonomy: KeywordTaxonomy
) -> tuple[str, ...]:
    if not resume_text:
        return (canonical,)
    term = next((item for item in taxonomy.terms if item.canonical == canonical), None)
    forms = term.forms if term else (canonical,)
    evidence = []
    for line in resume_text.splitlines():
        cleaned = " ".join(line.split())
        if not cleaned:
            continue
        if any(
            re.search(
                rf"(?<![\w+#]){re.escape(form)}(?![\w+#])",
                cleaned,
                flags=re.IGNORECASE,
            )
            for form in forms
        ):
            evidence.append(cleaned)
        if len(evidence) == 3:
            break
    return tuple(evidence) or (canonical,)
