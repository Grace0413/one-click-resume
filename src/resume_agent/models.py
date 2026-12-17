"""Core domain models shared across the resume pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ReviewStatus(StrEnum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class SupportStatus(StrEnum):
    SUPPORTED = "supported"
    REVIEW_REQUIRED = "review_required"
    UNSUPPORTED = "unsupported"


class Priority(StrEnum):
    P0 = "P0"
    P1 = "P1"
    P2 = "P2"


class GapStatus(StrEnum):
    PRESENT = "present"
    SUPPORTED_BUT_MISSING = "supported_but_missing"
    SUPPORTED_BUT_WEAK = "supported_but_weak"
    UNSUPPORTED = "unsupported"


class KeywordAction(StrEnum):
    EMPHASIZE_EXISTING = "emphasize_existing"
    ADD_SUPPORTED = "add_supported"
    STRENGTHEN_SUPPORTED = "strengthen_supported"
    KEEP_AS_IS = "keep_as_is"
    DO_NOT_ADD = "do_not_add"


@dataclass(frozen=True)
class Metric:
    id: str
    value: str
    description: str


@dataclass(frozen=True)
class ExperienceFact:
    id: str
    experience_id: str
    statement: str
    technologies: tuple[str, ...] = ()
    metric_ids: tuple[str, ...] = ()
    review_status: ReviewStatus = ReviewStatus.PENDING_REVIEW
    source: str = ""


@dataclass(frozen=True)
class ExperienceRecord:
    id: str
    organization: str
    title: str
    location: str
    start_date: str
    end_date: str
    review_status: ReviewStatus


@dataclass(frozen=True)
class Keyword:
    canonical: str
    category: str
    priority: Priority
    evidence: tuple[str, ...] = ()
    requirement_group: str | None = None


@dataclass(frozen=True)
class RoleMetadata:
    company: str | None = None
    title: str | None = None
    location: str | None = None
    experience_requirement: str | None = None
    education_requirement: str | None = None


@dataclass(frozen=True)
class JDAnalysis:
    metadata: RoleMetadata
    keywords: tuple[Keyword, ...]
    responsibility_sentences: tuple[str, ...] = ()


@dataclass(frozen=True)
class KeywordMatch:
    keyword: Keyword
    status: GapStatus
    action: KeywordAction
    assessment: str
    matched_fact_ids: tuple[str, ...] = ()
    resume_evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class CategoryScore:
    category: str
    earned_weight: int
    possible_weight: int

    @property
    def percentage(self) -> float:
        if self.possible_weight == 0:
            return 100.0
        return round(100 * self.earned_weight / self.possible_weight, 1)


@dataclass(frozen=True)
class ATSAnalysis:
    overall_score: float
    category_scores: tuple[CategoryScore, ...]
    matches: tuple[KeywordMatch, ...]


@dataclass(frozen=True)
class TailoredBullet:
    text: str
    experience_id: str
    source_fact_ids: tuple[str, ...]
    claimed_technologies: tuple[str, ...] = ()
    claimed_metric_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    support_status: SupportStatus
    details: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ValidationResult:
    issues: tuple[ValidationIssue, ...]

    @property
    def is_renderable(self) -> bool:
        return not self.issues


@dataclass(frozen=True)
class ProposedBulletResult:
    bullet: TailoredBullet
    validation: ValidationResult
    replaces_master_bullet_ids: tuple[str, ...] = ()
    selection_priority: int = 3
    compact_text: str | None = None
    target_keywords: tuple[str, ...] = ()
    edit_reason: str = "keyword"
    positioning_rationale: str = ""


@dataclass(frozen=True)
class TailoringProposal:
    bullets: tuple[ProposedBulletResult, ...]
    unsupported_keywords: tuple[str, ...]
    review_required: bool = True
    skills: dict[str, Any] | None = None
    reviewed_master_ids: tuple[str, ...] = ()

    @property
    def is_valid(self) -> bool:
        return all(item.validation.is_renderable for item in self.bullets)
