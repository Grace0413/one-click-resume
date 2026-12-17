"""Shared checkout policy. All commands run at repository root."""

from pathlib import Path

import yaml


def load_settings() -> dict:
    settings = yaml.safe_load(
        Path("data/workflow_settings.yaml").read_text(encoding="utf-8")
    )
    if settings["schema_version"] != 1 or not settings["require_one_page"]:
        raise ValueError("Expected version 1 of the one-page workflow.")
    return settings
