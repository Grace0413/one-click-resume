"""Loading and approval checks for stable resume profile data."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .models import ReviewStatus


def load_profile(path: str | Path, *, require_approved: bool = True) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as stream:
        profile = yaml.safe_load(stream)
    status = ReviewStatus(profile.get("review_status", "pending_review"))
    if require_approved and status is not ReviewStatus.APPROVED:
        raise ValueError("Resume profile must be approved before PDF rendering.")
    return profile
