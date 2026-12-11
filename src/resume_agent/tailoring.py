"""Fact selection and constrained bullet-proposal generation."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from .facts import FactDatabase
from .keywords import KeywordTaxonomy
from .llm import StructuredLLM
from .models import (
    ATSAnalysis,
    GapStatus,
    JDAnalysis,
    KeywordAction,
    ProposedBulletResult,
    TailoredBullet,
    TailoringProposal,
)
from .validation import validate_bullet
from .master_resume import MasterBullet


PROPOSAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "bullets": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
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
                ],
            },
        }
    },
    "required": ["bullets"],
}


def select_candidate_fact_ids(
    ats: ATSAnalysis,
    database: FactDatabase,
    priority_weights: dict[str, int],
    limit: int = 16,
) -> tuple[str, ...]:
    scores: dict[str, int] = defaultdict(int)
    for match in ats.matches:
        if match.action not in {
            KeywordAction.EMPHASIZE_EXISTING,
            KeywordAction.ADD_SUPPORTED,
            KeywordAction.STRENGTHEN_SUPPORTED,
        }:
            continue
        weight = priority_weights[match.keyword.priority.value]
        for fact_id in match.matched_fact_ids:
            scores[fact_id] += weight
    ranked = sorted(scores, key=lambda fact_id: (-scores[fact_id], fact_id))
    return tuple(ranked[:limit])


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
) -> TailoringProposal:
    candidate_ids = select_candidate_fact_ids(
        ats, database, taxonomy.priority_weights
    )
    facts = [database.facts[fact_id] for fact_id in candidate_ids]
    metric_ids = {metric_id for fact in facts for metric_id in fact.metric_ids}
    payload = {
        "jd": {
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
    raw_bullets = raw.get("bullets", [])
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
        known_master_ids = {
            master_bullet.id
            for bullets in (master_resume or {}).values()
            for master_bullet in bullets
        }
        if master_resume is not None and not set(replacements) <= known_master_ids:
            raise ValueError("LLM referenced an unknown master bullet ID.")
        target_keywords = tuple(item.get("target_keywords", ()))
        permitted_keywords = {
            match.keyword.canonical
            for match in ats.matches
            if match.action
            in {
                KeywordAction.EMPHASIZE_EXISTING,
                KeywordAction.ADD_SUPPORTED,
                KeywordAction.STRENGTHEN_SUPPORTED,
            }
        }
        if not set(target_keywords) <= permitted_keywords:
            raise ValueError("Proposal targets a keyword that is not eligible for editing.")
        results.append(
            ProposedBulletResult(
                bullet=bullet,
                validation=validation,
                replaces_master_bullet_ids=replacements,
                selection_priority=int(item.get("selection_priority", 3)),
                compact_text=item.get("compact_text"),
                target_keywords=target_keywords,
            )
        )

    return TailoringProposal(
        bullets=tuple(results),
        unsupported_keywords=tuple(payload["unsupported_keywords"]),
    )
