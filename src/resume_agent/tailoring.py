"""Fact selection and constrained bullet-proposal generation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .facts import FactDatabase
from .keywords import KeywordTaxonomy
from .llm import StructuredLLM
from .master_resume import MasterBullet
from .models import (
    ATSAnalysis,
    GapStatus,
    JDAnalysis,
    ProposedBulletResult,
    ReviewStatus,
    TailoredBullet,
    TailoringProposal,
)
from .settings import load_settings
from .validation import validate_bullet

PROPOSAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "reviewed_master_ids": {"type": "array", "items": {"type": "string"}},
        "skill_groups": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["label", "values"],
                "properties": {
                    "label": {"type": "string"},
                    "values": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "skill_sources": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["skill", "fact_ids"],
                "properties": {
                    "skill": {"type": "string"},
                    "fact_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "bullets": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "edit_reason": {
                        "type": "string",
                        "enum": ["keyword", "role_positioning"],
                    },
                    "positioning_rationale": {"type": "string"},
                    "text": {"type": "string"},
                    "experience_id": {"type": "string"},
                    "source_fact_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "claimed_technologies": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "claimed_metric_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "replaces_master_bullet_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "selection_priority": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 5,
                    },
                    "compact_text": {"type": ["string", "null"]},
                    "target_keywords": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": [
                    "text",
                    "experience_id",
                    "source_fact_ids",
                    "claimed_technologies",
                    "claimed_metric_ids",
                    "replaces_master_bullet_ids",
                    "selection_priority",
                    "compact_text",
                    "target_keywords",
                    "edit_reason",
                    "positioning_rationale",
                ],
            },
        },
    },
    "required": ["bullets", "reviewed_master_ids", "skill_groups", "skill_sources"],
}


def generate_proposal(
    *,
    jd: JDAnalysis,
    ats: ATSAnalysis,
    database: FactDatabase,
    taxonomy: KeywordTaxonomy,
    llm: StructuredLLM,
    prompt_path: str | Path,
    master_resume: dict[str, tuple[MasterBullet, ...]] | None = None,
    max_bullets: int = 10,
    profile: dict[str, Any] | None = None,
    jd_text: str = "",
) -> TailoringProposal:
    settings = load_settings()
    facts = [
        fact
        for fact in database.facts.values()
        if fact.review_status is ReviewStatus.APPROVED
        and (master_resume is None or fact.experience_id in master_resume)
    ]
    metric_ids = {metric_id for fact in facts for metric_id in fact.metric_ids}
    payload = {
        "approved_skills": (profile or {}).get("skills", {}),
        "role_positioning_policy": settings["role_positioning_policy"],
        "skills_policy": settings["skills_policy"],
        "jd": {
            "text": jd_text,
            "responsibilities": jd.responsibility_sentences,
            "metadata": {
                "company": jd.metadata.company,
                "title": jd.metadata.title,
            },
            "keywords": [
                {
                    "canonical": item.canonical,
                    "category": item.category,
                    "priority": item.priority.value,
                    "status": next(
                        match.status.value
                        for match in ats.matches
                        if match.keyword.canonical == item.canonical
                    ),
                    "action": next(
                        match.action.value
                        for match in ats.matches
                        if match.keyword.canonical == item.canonical
                    ),
                }
                for item in jd.keywords
            ],
        },
        "constraints": {
            "max_bullets": max_bullets,
            "one_or_two_lines_per_bullet": True,
            "use_only_supplied_fact_ids": True,
            "do_not_add_unsupported_keywords": True,
        },
        "facts": [
            {
                "id": fact.id,
                "experience_id": fact.experience_id,
                "statement": fact.statement,
                "technologies": list(fact.technologies),
                "metric_ids": list(fact.metric_ids),
            }
            for fact in facts
        ],
        "metrics": [
            {
                "id": database.metrics[metric_id].id,
                "value": database.metrics[metric_id].value,
                "description": database.metrics[metric_id].description,
            }
            for metric_id in sorted(metric_ids)
        ],
        "unsupported_keywords": [
            match.keyword.canonical
            for match in ats.matches
            if match.status is GapStatus.UNSUPPORTED
        ],
        "master_resume": [
            {
                "id": bullet.id,
                "experience_id": bullet.experience_id,
                "text": bullet.text,
                "priority": bullet.priority,
                "source_fact_ids": list(bullet.source_fact_ids),
            }
            for bullets in (master_resume or {}).values()
            for bullet in bullets
        ],
    }
    instructions = Path(prompt_path).read_text(encoding="utf-8")
    raw = llm.generate(
        instructions=instructions,
        payload=payload,
        schema=PROPOSAL_SCHEMA,
    )
    raw_bullets = raw["bullets"]
    reviewed = raw["reviewed_master_ids"]
    expected_ids = {b.id for group in (master_resume or {}).values() for b in group}
    if settings["role_positioning_policy"]["review_every_master_bullet"] and (
        set(reviewed) != expected_ids or len(reviewed) != len(expected_ids)
    ):
        raise ValueError(
            "Review each master bullet exactly once in reviewed_master_ids."
        )
    groups = raw["skill_groups"]
    if (
        settings["skills_policy"]["review_every_application"]
        and payload["approved_skills"]
        and not groups
    ):
        raise ValueError("Provide the reviewed Skills section.")
    skills = (
        {
            "categories": groups,
            "source_fact_ids": {
                row["skill"]: row["fact_ids"] for row in raw["skill_sources"]
            },
        }
        if groups
        else None
    )
    if len(raw_bullets) > max_bullets:
        raise ValueError(f"LLM returned more than {max_bullets} bullets.")

    results = []
    for item in raw_bullets:
        bullet = TailoredBullet(
            text=item["text"].strip(),
            experience_id=item["experience_id"],
            source_fact_ids=tuple(item["source_fact_ids"]),
            claimed_technologies=tuple(item["claimed_technologies"]),
            claimed_metric_ids=tuple(item["claimed_metric_ids"]),
        )
        validation = validate_bullet(bullet, database, taxonomy=taxonomy)
        replacements = tuple(item.get("replaces_master_bullet_ids", ()))
        known = {b.id for b in (master_resume or {}).get(bullet.experience_id, ())}
        if not replacements or not set(replacements) <= known:
            raise ValueError(
                "Each edit must replace master bullets in the same experience."
            )
        target_keywords = tuple(item["target_keywords"])
        permitted = {
            m.keyword.canonical
            for m in ats.matches
            if m.action.value
            in settings["keyword_decision_gate"]["allowed_edit_actions"]
        }
        if not set(target_keywords) <= permitted:
            raise ValueError(
                "Proposal targets a keyword that is not eligible for editing."
            )
        if (
            item["edit_reason"] not in ("role_positioning", "keyword")
            or not item["positioning_rationale"].strip()
        ):
            raise ValueError("Provide an edit reason and positioning rationale.")
        if item["edit_reason"] == "keyword" and not target_keywords:
            raise ValueError("Keyword edits must name their targets.")
        if not 1 <= item["selection_priority"] <= 5:
            raise ValueError("Priority must be between 1 and 5.")
        if item.get("compact_text") and len(item["compact_text"]) >= len(bullet.text):
            raise ValueError("Compact text must be shorter than the main bullet.")
        results.append(
            ProposedBulletResult(
                bullet=bullet,
                validation=validation,
                replaces_master_bullet_ids=replacements,
                selection_priority=int(item.get("selection_priority", 3)),
                compact_text=item.get("compact_text"),
                target_keywords=target_keywords,
                edit_reason=item["edit_reason"],
                positioning_rationale=item["positioning_rationale"],
            )
        )

    return TailoringProposal(
        bullets=tuple(results),
        skills=skills,
        reviewed_master_ids=tuple(reviewed),
        unsupported_keywords=tuple(payload["unsupported_keywords"]),
    )
