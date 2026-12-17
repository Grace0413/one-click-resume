"""Explicit, tamper-evident human approval artifacts."""

from __future__ import annotations

import json
from collections.abc import Iterable
from hashlib import sha256
from typing import Any


class ApprovalError(ValueError):
    pass


def canonical_hash(value: Any) -> str:
    encoded = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def create_approval(
    proposal_document: dict[str, Any],
    approved_indexes: Iterable[int],
    *,
    reviewer: str,
    notes: str = "",
) -> dict[str, Any]:
    bullets = proposal_document.get("proposal", {}).get("bullets")
    if not isinstance(bullets, list):
        raise ApprovalError("Proposal must include a bullet list.")
    indexes = sorted(set(approved_indexes))
    if not reviewer.strip():
        raise ApprovalError("Reviewer must be recorded.")
    if not indexes and bullets:
        raise ApprovalError("At least one bullet must be explicitly approved.")
    for index in indexes:
        if index < 0 or index >= len(bullets):
            raise ApprovalError(f"Bullet index is out of range: {index}")
        issues = bullets[index].get("validation", {}).get("issues", [])
        if issues:
            raise ApprovalError(f"Bullet {index} has unresolved validation issues.")

    proposal_payload = proposal_document.get("proposal")
    if not isinstance(proposal_payload, dict):
        raise ApprovalError("Proposal document is missing its proposal payload.")
    return {
        "status": "approved",
        "proposal_sha256": canonical_hash(proposal_payload),
        "approved_bullet_indexes": indexes,
        "reviewer": reviewer.strip(),
        "notes": notes,
    }


def verify_approval(
    proposal_document: dict[str, Any], approval: dict[str, Any]
) -> tuple[int, ...]:
    if approval.get("status") != "approved":
        raise ApprovalError("Approval status is not approved.")
    proposal_payload = proposal_document.get("proposal")
    if canonical_hash(proposal_payload) != approval.get("proposal_sha256"):
        raise ApprovalError("Proposal changed after approval.")
    indexes = tuple(approval.get("approved_bullet_indexes", []))
    bullets = proposal_payload["bullets"]
    if not indexes and bullets:
        raise ApprovalError("Approval contains no bullets.")
    for index in indexes:
        if not isinstance(index, int) or index < 0 or index >= len(bullets):
            raise ApprovalError(f"Approved bullet index is invalid: {index}")
        if bullets[index].get("validation", {}).get("issues", []):
            raise ApprovalError(f"Approved bullet {index} is invalid.")
    return indexes
