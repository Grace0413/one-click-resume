"""Narrow structured-output boundary for LLM providers."""

from __future__ import annotations

import json
from typing import Any, Protocol


class StructuredLLM(Protocol):
    def generate(
        self,
        *,
        instructions: str,
        payload: dict[str, Any],
        schema: dict[str, Any],
    ) -> dict[str, Any]: ...


class OpenAIResponsesLLM:
    """Optional OpenAI Responses API adapter.

    The import is lazy so deterministic workflows do not require the SDK.
    A model must be explicitly supplied by the caller; this package does not
    silently change model behavior as defaults evolve.
    """

    def __init__(self, model: str) -> None:
        if not model.strip():
            raise ValueError("An explicit OpenAI model is required.")
        try:
            from openai import OpenAI
        except ImportError as error:
            raise RuntimeError(
                "Install the LLM extra with: python -m pip install -e '.[llm]'"
            ) from error
        self._client = OpenAI()
        self._model = model

    def generate(
        self,
        *,
        instructions: str,
        payload: dict[str, Any],
        schema: dict[str, Any],
    ) -> dict[str, Any]:
        response = self._client.responses.create(
            model=self._model,
            instructions=instructions,
            input=json.dumps(payload, ensure_ascii=False),
            text={
                "format": {
                    "type": "json_schema",
                    "name": "resume_tailoring_proposal",
                    "strict": True,
                    "schema": schema,
                }
            },
        )
        return json.loads(response.output_text)


class LocalEdits:
    """Replay structured edits written in the local workspace, without an API."""

    def __init__(self, path):
        self.path = path

    def generate(self, **_):
        return json.loads(self.path.read_text(encoding="utf-8"))
