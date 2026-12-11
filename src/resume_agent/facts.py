"""Loading and indexing for the structured fact database."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .models import ExperienceFact, ExperienceRecord, Metric, ReviewStatus


@dataclass(frozen=True)
class FactDatabase:
    facts: dict[str, ExperienceFact]
    metrics: dict[str, Metric]
    experience_statuses: dict[str, ReviewStatus]
    experiences: dict[str, ExperienceRecord]

    @classmethod
    def load(cls, path: str | Path) -> "FactDatabase":
        with Path(path).open(encoding="utf-8") as stream:
            document = yaml.safe_load(stream)
        return cls.from_mapping(document)

    @classmethod
    def from_mapping(cls, document: dict[str, Any]) -> "FactDatabase":
        metrics = {
            item["id"]: Metric(
                id=item["id"],
                value=str(item["value"]),
                description=item["description"],
            )
            for item in document.get("metrics", [])
        }
        facts: dict[str, ExperienceFact] = {}
        experience_statuses: dict[str, ReviewStatus] = {}
        experiences: dict[str, ExperienceRecord] = {}
        for experience in document.get("experiences", []):
            experience_id = experience["id"]
            status = ReviewStatus(experience.get("review_status", "pending_review"))
            experience_statuses[experience_id] = status
            experiences[experience_id] = ExperienceRecord(
                id=experience_id,
                organization=experience.get("organization", ""),
                title=experience.get("title", ""),
                location=experience.get("location", ""),
                start_date=str(experience.get("start_date", "")),
                end_date=str(experience.get("end_date", "")),
                review_status=status,
            )
            for item in experience.get("facts", []):
                fact_id = item["id"]
                if fact_id in facts:
                    raise ValueError(f"Duplicate fact ID: {fact_id}")
                facts[fact_id] = ExperienceFact(
                    id=fact_id,
                    experience_id=experience_id,
                    statement=item["statement"],
                    technologies=tuple(item.get("technologies", [])),
                    metric_ids=tuple(item.get("metric_ids", [])),
                    review_status=status,
                    source="original_resume.docx",
                )
        database = cls(
            facts=facts,
            metrics=metrics,
            experience_statuses=experience_statuses,
            experiences=experiences,
        )
        database.validate_references()
        return database

    def validate_references(self) -> None:
        for fact in self.facts.values():
            missing = set(fact.metric_ids) - self.metrics.keys()
            if missing:
                raise ValueError(
                    f"Fact {fact.id} references unknown metrics: {sorted(missing)}"
                )
