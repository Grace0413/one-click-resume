"""Structured baseline resume and incremental edit application."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class MasterBullet:
    id: str
    experience_id: str
    text: str
    source_fact_ids: tuple[str, ...]
    priority: int
    compact_text: str | None = None


def load_master_resume(path: str | Path) -> dict[str, tuple[MasterBullet, ...]]:
    with Path(path).open(encoding="utf-8") as stream:
        document = yaml.safe_load(stream)
    if document.get("review_status") != "approved":
        raise ValueError("Master resume must be approved before tailoring.")
    result = {}
    seen = set()
    for experience_id, experience in document.get("experiences", {}).items():
        bullets = []
        for item in experience.get("bullets", []):
            if item["id"] in seen:
                raise ValueError(f"Duplicate master bullet ID: {item['id']}")
            seen.add(item["id"])
            bullets.append(
                MasterBullet(
                    id=item["id"],
                    experience_id=experience_id,
                    text=item["text"],
                    source_fact_ids=tuple(item.get("source_fact_ids", [])),
                    priority=int(item.get("priority", 1)),
                    compact_text=item.get("compact_text"),
                )
            )
        result[experience_id] = tuple(bullets)
    return result


def apply_approved_edits(
    master: dict[str, tuple[MasterBullet, ...]],
    proposal_document: dict[str, Any],
    approved_indexes: tuple[int, ...],
) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    composed = {
        experience_id: [
            {
                "id": bullet.id,
                "text": bullet.text,
                "priority": bullet.priority,
                "source": "master",
                "compact_text": bullet.compact_text,
            }
            for bullet in bullets
        ]
        for experience_id, bullets in master.items()
    }
    changes = []
    proposal_bullets = proposal_document["proposal"]["bullets"]
    for index in approved_indexes:
        item = proposal_bullets[index]
        bullet = item["bullet"]
        replacements = item.get("replaces_master_bullet_ids", [])
        experience_id = bullet["experience_id"]
        existing = composed.get(experience_id, [])
        positions = [
            position
            for position, current in enumerate(existing)
            if current["id"] in replacements
        ]
        if replacements and len(positions) != len(replacements):
            missing = set(replacements) - {item["id"] for item in existing}
            raise ValueError(f"Unknown replacement bullet IDs: {sorted(missing)}")
        insert_at = min(positions) if positions else len(existing)
        before = [item for item in existing if item["id"] in replacements]
        existing[:] = [item for item in existing if item["id"] not in replacements]
        tailored = {
            "id": f"proposal.{index}",
            "text": bullet["text"],
            "priority": int(item.get("selection_priority", 5)),
            "source": "proposal",
            "compact_text": item.get("compact_text"),
        }
        existing.insert(insert_at, tailored)
        changes.append(
            {
                "proposal_index": index,
                "experience_id": experience_id,
                "before": [entry["text"] for entry in before],
                "after": bullet["text"],
                "target_keywords": item.get("target_keywords", []),
                "edit_reason": item.get("edit_reason"),
                "positioning_rationale": item.get("positioning_rationale"),
                "source_fact_ids": bullet["source_fact_ids"],
                "replaces_master_bullet_ids": replacements,
            }
        )
    return composed, changes
