from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from ..core.schemas import QueryAnalysis, RetrievedChunk
from .interfaces import LLMGenerationError
from .prompting import build_grounded_messages


DEFAULT_OPENAI_MODEL = "gpt-4.1-mini"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_TIMEOUT_SECONDS = 45


@dataclass(slots=True)
class OpenAICompatibleConfig:
    api_key: str
    model: str = DEFAULT_OPENAI_MODEL
    base_url: str = DEFAULT_OPENAI_BASE_URL
    timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls) -> "OpenAICompatibleConfig":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise LLMGenerationError("OPENAI_API_KEY is not set.")
        return cls(
            api_key=api_key,
            model=os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL),
            base_url=os.getenv("OPENAI_BASE_URL", DEFAULT_OPENAI_BASE_URL).rstrip("/"),
            timeout_seconds=int(os.getenv("OPENAI_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS))),
        )


class OpenAICompatibleGenerator:
    """Small OpenAI-compatible chat completions adapter using stdlib only."""

    def __init__(self, config: OpenAICompatibleConfig) -> None:
        self.config = config

    @classmethod
    def from_env(cls) -> "OpenAICompatibleGenerator":
        return cls(OpenAICompatibleConfig.from_env())

    def generate(self, analysis: QueryAnalysis, chunks: list[RetrievedChunk]) -> dict[str, Any]:
        body = {
            "model": self.config.model,
            "messages": build_grounded_messages(analysis, chunks),
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
        }
        request = urllib.request.Request(
            f"{self.config.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                response_data = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise LLMGenerationError(f"LLM request failed: {exc}") from exc

        try:
            content = response_data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMGenerationError("LLM response missing message content.") from exc

        return parse_json_payload(content)


def parse_json_payload(content: str) -> dict[str, Any]:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMGenerationError("LLM response is not valid JSON.") from exc
    if not isinstance(payload, dict):
        raise LLMGenerationError("LLM response JSON must be an object.")
    if not isinstance(payload.get("answer"), str):
        raise LLMGenerationError("LLM response must include string field 'answer'.")
    if not isinstance(payload.get("citations"), list):
        raise LLMGenerationError("LLM response must include list field 'citations'.")
    return payload
